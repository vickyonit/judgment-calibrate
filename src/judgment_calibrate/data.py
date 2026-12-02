"""Reading cases and scores, label parsing, split assignment."""
from __future__ import annotations

import csv
import json
import random
from dataclasses import dataclass, replace
from pathlib import Path

from .errors import UsageError

TRUE = {"true", "1", "yes", "y"}
FALSE = {"false", "0", "no", "n"}


@dataclass(frozen=True)
class Case:
    id: str
    text: str
    label: bool
    split: str | None = None


def parse_label(v, where: str) -> bool:
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    if s in TRUE:
        return True
    if s in FALSE:
        return False
    raise UsageError(f"{where}: label must be true/false, 1/0 or yes/no, got {v!r}")


def load_cases(path: str | Path) -> list[Case]:
    p = Path(path)
    if not p.exists():
        raise UsageError(f"data file not found: {path}")
    rows: list[dict] = []
    if p.suffix.lower() in (".jsonl", ".ndjson"):
        with open(p, encoding="utf-8") as f:
            for ln, line in enumerate(f, 1):
                if line.strip():
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError:
                        raise UsageError(f"{path}:{ln}: not valid JSON")
    else:
        with open(p, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    cases: list[Case] = []
    seen: set[str] = set()
    for i, r in enumerate(rows, 1):
        where = f"{path} row {i}"
        for col in ("id", "text", "label"):
            if col not in r or r[col] is None or (isinstance(r[col], str) and not r[col].strip()):
                raise UsageError(f"{where}: missing {col}")
        cid = str(r["id"])
        if cid in seen:
            raise UsageError(f"{where}: duplicate id {cid!r}")
        seen.add(cid)
        split = r.get("split") or None
        if split is not None:
            split = str(split).strip()
            if split not in ("calibrate", "test"):
                raise UsageError(f"{where}: split must be calibrate or test, got {split!r}")
        cases.append(Case(cid, str(r["text"]), parse_label(r["label"], where), split))
    if not cases:
        raise UsageError(f"{path}: no rows")
    return cases


def duplicate_text_conflicts(cases: list[Case]) -> int:
    by: dict[str, set[bool]] = {}
    for c in cases:
        by.setdefault(c.text, set()).add(c.label)
    return sum(1 for v in by.values() if len(v) > 1)


def assign_splits(cases: list[Case], seed: int) -> tuple[list[Case], bool]:
    """If no case has a split, assign a seeded, label-stratified 50/50 split."""
    have = [c.split for c in cases]
    if all(have):
        return cases, False
    if any(have):
        raise UsageError("split must be present on every row or on none")
    rng = random.Random(f"{seed}:split")
    assigned: dict[str, str] = {}
    for label in (True, False):
        group = sorted((c for c in cases if c.label is label), key=lambda c: c.id)
        rng.shuffle(group)
        half = (len(group) + 1) // 2
        for j, c in enumerate(group):
            assigned[c.id] = "calibrate" if j < half else "test"
    return [replace(c, split=assigned[c.id]) for c in cases], True


def write_splits(cases: list[Case], path: Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "split"])
        for c in sorted(cases, key=lambda c: c.id):
            w.writerow([c.id, c.split])


def read_scores(paths: list[str]) -> list[dict]:
    """Read one or more scores.csv files: id,split,label,p,status. Later files win on duplicate ids."""
    by: dict[str, dict] = {}
    for path in paths:
        if not Path(path).exists():
            raise UsageError(f"scores file not found: {path}")
        with open(path, newline="", encoding="utf-8") as f:
            for i, r in enumerate(csv.DictReader(f), 1):
                where = f"{path} row {i}"
                for col in ("id", "split", "label", "p", "status"):
                    if col not in r:
                        raise UsageError(f"{where}: missing column {col}")
                if r["split"] not in ("calibrate", "test"):
                    raise UsageError(f"{where}: bad split {r['split']!r}")
                status = r["status"]
                p = None
                if status == "ok":
                    try:
                        p = float(r["p"])
                    except ValueError:
                        raise UsageError(f"{where}: p is not a number")
                    if not (0.0 <= p <= 1.0) or p != p:
                        raise UsageError(f"{where}: p must be between 0 and 1")
                by[r["id"]] = {"id": r["id"], "split": r["split"],
                               "label": 1 if parse_label(r["label"], where) else 0,
                               "p": p, "status": status}
    return sorted(by.values(), key=lambda r: r["id"])
