"""Bounded-concurrency runner with resume, spend cap and a persistent spend ledger."""
from __future__ import annotations

import csv
import json
import math
import os
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from pathlib import Path

from .cache import Cache, request_key
from .config import Config
from .data import Case


def ledger_path() -> Path:
    env = os.environ.get("JUDGMENT_CALIBRATE_LEDGER")
    return Path(env) if env else Path.home() / ".judgment-calibrate" / "spend.jsonl"


def ledger_total(path: Path | None = None) -> float:
    path = path or ledger_path()
    total = 0.0
    if path.exists():
        for line in open(path, encoding="utf-8"):
            try:
                total += float(json.loads(line).get("usd", 0.0))
            except (json.JSONDecodeError, ValueError, TypeError):
                pass
    return total


def ledger_append(usd: float, out_dir: Path, path: Path | None = None) -> None:
    path = path or ledger_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                            "run_dir": str(out_dir), "usd": round(usd, 10)}) + "\n")


# Measured at G1 (2026-12-02, 100 requests): mean 384 input tokens per request, where
# characters / 4 for the text plus the question wording came to about 150. The rest is
# provider-side wrapping, so the fixed overhead is set from that measurement.
OVERHEAD_TOKENS = 230


def estimate_tokens(text: str, cfg: Config) -> int:
    """No tokenizer: characters / 4, plus the question wording, plus the measured fixed overhead."""
    q = json.dumps(cfg.question.wire(), ensure_ascii=False)
    return math.ceil(len(text) / 4) + math.ceil(len(q) / 4) + OVERHEAD_TOKENS


@dataclass
class RunResult:
    ok: int = 0
    cached: int = 0
    failed: int = 0
    not_run: int = 0
    spent_usd: float = 0.0
    stop_reason: str | None = None   # None, "cap", "total_cap", "auth", "interrupted"
    models_seen: set[str] = field(default_factory=set)
    attempts_extra: int = 0


def plan_requests(cases: list[Case], cfg: Config, base_url: str | None = None):
    """Unique requests: key -> (text, [case ids])."""
    uniq: dict[str, tuple[str, list[str]]] = {}
    wire = cfg.question.wire()
    for c in cases:
        k = request_key(cfg.provider, base_url or cfg.base_url, cfg.model, c.text, wire, cfg.question.name)
        uniq.setdefault(k, (c.text, []))[1].append(c.id)
    return uniq


def run_cases(cases: list[Case], cfg: Config, provider, cache: Cache, out_dir: Path,
              log=print, ledger: Path | None = None) -> RunResult:
    res = RunResult()
    uniq = plan_requests(cases, cfg)
    pending = [(k, t, ids) for k, (t, ids) in uniq.items() if k not in cache.success]
    res.cached = sum(len(ids) for k, (t, ids) in uniq.items() if k in cache.success)
    already = ledger_total(ledger)
    wire = cfg.question.wire()
    price = provider.price_per_input_token

    reserved = 0.0
    spent = 0.0
    max_actual = 0.0   # largest real cost seen so far; reservations never go below it
    inflight: dict = {}
    idx = 0
    pool = ThreadPoolExecutor(max_workers=cfg.concurrency)
    try:
        while idx < len(pending) or inflight:
            # dispatch while capacity and budget allow
            # One warm-up request first, so the real per-request cost is known before a burst is dispatched.
            width = cfg.concurrency if max_actual > 0 else 1
            while idx < len(pending) and len(inflight) < width and not res.stop_reason:
                k, text, ids = pending[idx]
                est = max(estimate_tokens(text, cfg) * price, max_actual)
                if already + spent + reserved + est > cfg.total_cap_usd:
                    res.stop_reason = "total_cap"
                    break
                if spent + reserved + est > cfg.max_spend_usd:
                    res.stop_reason = "cap"
                    break
                reserved += est
                fut = pool.submit(provider.ask, text, cfg.question)
                inflight[fut] = (k, ids, est)
                idx += 1
            if not inflight:
                break
            done, _ = wait(list(inflight), return_when=FIRST_COMPLETED)
            for fut in done:
                k, ids, est = inflight.pop(fut)
                reserved -= est
                try:
                    ans = fut.result()
                except Exception as e:  # provider bug: record kind only, never the message
                    from .providers.base import Answer
                    ans = Answer(error={"kind": type(e).__name__, "status": None})
                cost = (ans.input_tokens * price) if ans.input_tokens is not None else (
                    est if ans.error is None else 0.0)
                spent += cost
                if ans.input_tokens is not None:
                    max_actual = max(max_actual, cost)
                res.attempts_extra += max(0, ans.attempts - 1)
                if ans.error is None:
                    cache.append({"key": k, "ids": ids[:50], "status": "ok", "p": ans.p_yes,
                                  "model": ans.model_resolved, "answer": ans.answer,
                                  "usage": {"input_tokens": ans.input_tokens, "output_tokens": ans.output_tokens},
                                  "response_keys": ans.response_keys, "request_id": ans.request_id})
                    res.ok += len(ids)
                    if ans.model_resolved:
                        res.models_seen.add(ans.model_resolved)
                else:
                    cache.append({"key": k, "ids": ids[:50], "status": "error", "error": ans.error})
                    res.failed += len(ids)
                    if ans.error.get("kind") == "auth":
                        res.stop_reason = "auth"
            if res.stop_reason == "auth":
                break
    except KeyboardInterrupt:
        res.stop_reason = "interrupted"
        for f in inflight:
            f.cancel()
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
        res.spent_usd = spent
        ledger_append(spent, out_dir, ledger)
    res.not_run = sum(len(ids) for k, t, ids in pending[idx:]) + (
        sum(len(ids) for k, ids, e in inflight.values()) if res.stop_reason else 0)
    return res


def write_scores(cases_all: list[Case], selected_ids: set[str], cfg: Config, cache: Cache, out_dir: Path) -> Path:
    """scores.csv: every case with a cached success, plus selected cases that did not succeed."""
    wire = cfg.question.wire()
    rows = []
    for c in cases_all:
        k = request_key(cfg.provider, cfg.base_url, cfg.model, c.text, wire, cfg.question.name)
        hit = cache.success.get(k)
        if hit is not None:
            rows.append((c.id, c.split, "true" if c.label else "false", repr(float(hit["p"])), "ok"))
        elif c.id in selected_ids:
            err = cache.errors.get(k, {}).get("error", {})
            status = f"error:{err.get('kind', 'not_run')}" if k in cache.errors else "not_run"
            rows.append((c.id, c.split, "true" if c.label else "false", "", status))
    rows.sort(key=lambda r: r[0])
    path = out_dir / "scores.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "split", "label", "p", "status"])
        w.writerows(rows)
    return path
