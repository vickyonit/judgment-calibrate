"""Config loading (TOML via tomllib) and validation."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .errors import UsageError


@dataclass(frozen=True)
class Question:
    name: str
    type: str
    instructions: str | None = None
    criteria: dict[str, str] | None = None

    def wire(self) -> dict:
        q: dict = {"type": self.type}
        if self.instructions is not None:
            q["instructions"] = self.instructions
        if self.criteria:
            q["criteria"] = dict(self.criteria)
        return q


@dataclass(frozen=True)
class Config:
    question: Question
    provider: str = "jev"
    model: str = "jev-latest"
    base_url: str = "https://api.typesafe.ai/v1/systemone"
    api_key_env: str = "TYPESAFE_API_KEY"
    miss: int = 15
    false_alarm: int = 1
    concurrency: int = 8
    max_spend_usd: float = 1.0
    total_cap_usd: float = 1.0
    seed: int = 20261202
    raw: dict = field(default_factory=dict, compare=False)


def _int_pos(v, name):
    if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
        raise UsageError(f"config: {name} must be a positive integer")
    return v


def load_config(path: str | Path) -> Config:
    try:
        with open(path, "rb") as f:
            raw = tomllib.load(f)
    except FileNotFoundError:
        raise UsageError(f"config file not found: {path}")
    except tomllib.TOMLDecodeError as e:
        raise UsageError(f"config is not valid TOML: {e}")

    q = raw.get("question")
    if not isinstance(q, dict):
        raise UsageError("config: missing [question] table")
    qtype = q.get("type")
    if qtype == "choice":
        raise UsageError("choice questions are not supported yet (planned, see BACKLOG.md). Use type = \"noul\".")
    if qtype != "noul":
        raise UsageError("config: question.type must be \"noul\"")
    name = q.get("name")
    if not isinstance(name, str) or not name.strip():
        raise UsageError("config: question.name must be a non-empty string")
    instr = q.get("instructions")
    if instr is not None and not isinstance(instr, str):
        raise UsageError("config: question.instructions must be a string")
    crit = q.get("criteria")
    if crit is not None:
        if not isinstance(crit, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in crit.items()):
            raise UsageError("config: question.criteria must map \"true\"/\"false\" to strings")
        if set(crit) - {"true", "false"}:
            raise UsageError("config: noul criteria keys must be \"true\" and/or \"false\"")

    prov = raw.get("provider", {})
    costs = raw.get("costs", {})
    run = raw.get("run", {})
    provider = prov.get("name", "jev")
    if provider != "jev":
        raise UsageError(f"config: unknown provider {provider!r} (only \"jev\" is available)")
    cfg = Config(
        question=Question(name=name, type="noul", instructions=instr, criteria=crit),
        provider=provider,
        model=prov.get("model", "jev-latest"),
        base_url=prov.get("base_url", "https://api.typesafe.ai/v1/systemone"),
        api_key_env=prov.get("api_key_env", "TYPESAFE_API_KEY"),
        miss=_int_pos(costs.get("miss", 15), "costs.miss"),
        false_alarm=_int_pos(costs.get("false_alarm", 1), "costs.false_alarm"),
        concurrency=_int_pos(run.get("concurrency", 8), "run.concurrency"),
        max_spend_usd=float(run.get("max_spend_usd", 1.0)),
        total_cap_usd=float(run.get("total_cap_usd", 1.0)),
        seed=int(run.get("seed", 20261202)),
        raw=raw,
    )
    if cfg.max_spend_usd <= 0 or cfg.total_cap_usd <= 0:
        raise UsageError("config: spend caps must be positive")
    return cfg


def parse_costs(text: str) -> tuple[int, int]:
    """'15:1' means miss:false_alarm."""
    try:
        a, b = text.split(":")
        m, f = int(a), int(b)
    except ValueError:
        raise UsageError("--costs must look like 15:1 (miss:false_alarm, positive integers)")
    if m <= 0 or f <= 0:
        raise UsageError("--costs values must be positive integers")
    return m, f
