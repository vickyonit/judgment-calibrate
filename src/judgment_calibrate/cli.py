"""Command line interface. Exit codes: 0 ok, 2 bad input, 3 insufficient data, 4 API failure, 5 spend cap, 130 interrupted."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from . import __version__
from .cache import Cache
from .config import Config, load_config, parse_costs
from .data import assign_splits, duplicate_text_conflicts, load_cases, read_scores, write_splits
from .errors import InsufficientData, UsageError
from .providers.jev import JevProvider
from .report import build_report, fmt_t
from .runner import estimate_tokens, ledger_total, plan_requests, run_cases, write_scores

NOTICE = ("This will send the text of your cases to the model provider ({base}).\n"
          "Do not run it on data you are not allowed to share with that provider.")


def _confirm(out: Path, base_url: str, yes: bool) -> None:
    marker = out / ".confirmed"
    if marker.exists():
        return
    print(NOTICE.format(base=base_url), file=sys.stderr)
    if yes:
        pass
    elif sys.stdin.isatty():
        if input("Continue? [y/N] ").strip().lower() not in ("y", "yes"):
            raise UsageError("not confirmed")
    else:
        raise UsageError("first run in this directory needs --yes (or an interactive yes)")
    marker.write_text("confirmed\n")


def _git_commit() -> str | None:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5)
        return r.stdout.strip() or None if r.returncode == 0 else None
    except Exception:
        return None


def _cases(args, cfg: Config):
    cases = load_cases(args.data)
    cases, assigned = assign_splits(cases, cfg.seed)
    only = getattr(args, "only_split", None)
    selected = [c for c in cases if (only is None or c.split == only)]
    if args.limit if hasattr(args, "limit") else False:
        selected = selected[: args.limit]
    return cases, selected, assigned


def cmd_estimate(args) -> int:
    cfg = load_config(args.config)
    cases, selected, _ = _cases(args, cfg)
    uniq = plan_requests(selected, cfg)
    cached = 0
    if args.out and (Path(args.out) / "responses.jsonl").exists():
        cache = Cache(Path(args.out) / "responses.jsonl")
        cached = sum(1 for k in uniq if k in cache.success)
    todo = {k: v for k, v in uniq.items() if not (args.out and k in cache.success)} if cached else uniq
    toks = sum(estimate_tokens(t, cfg) for t, _ in todo.values())
    usd = toks * JevProvider.price_per_input_token
    print(f"cases selected:        {len(selected)}")
    print(f"unique requests:       {len(uniq)} ({cached} already cached)")
    print(f"requests to send:      {len(todo)}")
    print(f"estimated input tokens: {toks:,} (characters / 4 plus question wording; no tokenizer)")
    print(f"estimated cost:        ${usd:.4f} at $0.042 per million input tokens")
    print(f"caps: ${cfg.max_spend_usd:.2f} per run, ${cfg.total_cap_usd:.2f} total (spent so far: ${ledger_total():.4f})")
    return 0


def cmd_run(args) -> int:
    cfg = load_config(args.config)
    cases, selected, assigned = _cases(args, cfg)
    if not selected:
        raise UsageError("no cases selected")
    key = os.environ.get(cfg.api_key_env)
    if not key:
        raise UsageError(f"environment variable {cfg.api_key_env} is not set")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if ledger_total() >= cfg.total_cap_usd:
        print(f"Total spend cap of ${cfg.total_cap_usd:.2f} already reached (${ledger_total():.4f}).", file=sys.stderr)
        return 5
    _confirm(out, cfg.base_url, args.yes)
    if assigned:
        write_splits(cases, out / "splits.csv")
        print(f"No split column: assigned a seeded 50/50 split, written to {out / 'splits.csv'}")
    conflicts = duplicate_text_conflicts(cases)
    if conflicts:
        print(f"Warning: {conflicts} texts appear more than once with different labels.", file=sys.stderr)
    provider = JevProvider(cfg.model, cfg.base_url, key)
    cache = Cache(out / "responses.jsonl")
    if cfg.model.endswith("latest") and cache.success:
        print("Warning: model id 'latest' can change; cached responses may come from an older model. Pin a version for reproducible runs.", file=sys.stderr)
    t0 = time.time()
    res = run_cases(selected, cfg, provider, cache, out)
    write_scores(cases, {c.id for c in selected}, cfg, cache, out)
    meta = {
        "tool": "judgment-calibrate", "version": __version__, "git_commit": _git_commit(),
        "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "seconds": round(time.time() - t0, 1),
        "model_requested": cfg.model, "models_returned": sorted(res.models_seen),
        "base_url": cfg.base_url, "question": {"name": cfg.question.name, **cfg.question.wire()},
        "config_sha256": hashlib.sha256(json.dumps(cfg.raw, sort_keys=True).encode()).hexdigest(),
        "seed": cfg.seed, "cases_selected": len(selected), "scored_ok": res.ok, "from_cache": res.cached,
        "failed": res.failed, "not_run": res.not_run, "retried_attempts": res.attempts_extra,
        "spent_usd_this_run": round(res.spent_usd, 6), "cumulative_spend_usd": round(ledger_total(), 6),
        "stop_reason": res.stop_reason,
    }
    (out / "run.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    print(f"scored {res.ok} new, {res.cached} from cache, {res.failed} failed, {res.not_run} not run; "
          f"spent ${res.spent_usd:.4f} (cumulative ${ledger_total():.4f})")
    print(f"scores: {out / 'scores.csv'}")
    if res.stop_reason == "interrupted":
        return 130
    if res.stop_reason == "auth":
        print("The provider rejected the API key (401/403). Check the key in your environment.", file=sys.stderr)
        return 4
    if res.stop_reason in ("cap", "total_cap"):
        print(f"Stopped at the spend cap ({res.stop_reason}). Rerun to resume; cached results are kept.", file=sys.stderr)
        return 5
    if res.failed or res.not_run:
        print("Some cases are unscored. Rerun to retry them; cached results are kept.", file=sys.stderr)
        return 4
    return 0


def cmd_report(args) -> int:
    seed = args.seed
    miss, fa = 15, 1
    if args.config:
        cfg = load_config(args.config)
        miss, fa, seed = cfg.miss, cfg.false_alarm, (args.seed if args.seed is not None else cfg.seed)
    if args.costs:
        miss, fa = parse_costs(args.costs)
    if seed is None:
        seed = 20261202
    rows = read_scores(args.scores)
    texts = None
    if args.show_worst:
        if not args.data:
            raise UsageError("--show-worst needs --data so the case text can be looked up")
        texts = {c.id: c.text for c in load_cases(args.data)}
    out = Path(args.out)
    res = build_report(rows, out, miss, fa, seed, boot=args.boot, texts=texts, show_worst=args.show_worst)
    hk = res["costs"]["headline"]
    t = res["thresholds"][hk]
    print(f"costs {hk}: cost-implied threshold {t['cost_implied']:.4g}; data-based "
          f"{fmt_t(t['data_based']['t'])} (bootstrap range {fmt_t(t['bootstrap_range'][0]['t'])} to {fmt_t(t['bootstrap_range'][1]['t'])})")
    print("cost-implied threshold is inside the near-optimal band" if t["cost_implied_inside_band"]
          else "cost-implied threshold is OUTSIDE the near-optimal band")
    for w in res["warnings"]:
        print(f"warning: {w}")
    print(f"wrote {out / 'report.md'}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="judgment-calibrate", description=__doc__.split("\n")[0])
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("estimate", help="token and dollar estimate, no network")
    e.add_argument("--config", required=True)
    e.add_argument("--data", required=True)
    e.add_argument("--only-split", choices=["calibrate", "test"])
    e.add_argument("--out", help="output directory, to subtract cached requests")
    e.add_argument("--limit", type=int)
    e.set_defaults(fn=cmd_estimate)

    r = sub.add_parser("run", help="score cases with the provider, cache every response")
    r.add_argument("--config", required=True)
    r.add_argument("--data", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--only-split", choices=["calibrate", "test"])
    r.add_argument("--limit", type=int)
    r.add_argument("--yes", action="store_true", help="confirm that case text may be sent to the provider")
    r.set_defaults(fn=cmd_run)

    q = sub.add_parser("report", help="analyse scores offline, no key needed")
    q.add_argument("--scores", nargs="+", required=True)
    q.add_argument("--costs", help="miss:false_alarm, for example 15:1 (overrides --config)")
    q.add_argument("--config")
    q.add_argument("--out", default="report")
    q.add_argument("--seed", type=int)
    q.add_argument("--boot", type=int, default=2000, help=argparse.SUPPRESS)
    q.add_argument("--data", help="cases file, only used by --show-worst")
    q.add_argument("--show-worst", type=int, default=0, help="include the N most confident wrong cases (prints case text)")
    q.set_defaults(fn=cmd_report)
    return p


def _main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.fn(args)
    except UsageError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except InsufficientData as e:
        print(f"error: {e}", file=sys.stderr)
        return 3
    except KeyboardInterrupt:
        return 130


def main() -> None:
    sys.exit(_main())


if __name__ == "__main__":
    main()
