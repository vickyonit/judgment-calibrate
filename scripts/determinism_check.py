"""U2: ask the same case several times and report the spread of p. Uses the provider directly, no cache.

Usage: determinism_check.py CONFIG CASES_CSV [N_CASES=5] [REPEATS=20]
Prints ids and numbers only, never case text or the key.
"""
import csv
import os
import statistics
import sys
import time
import tomllib

from judgment_calibrate.config import Question
from judgment_calibrate.providers.jev import JevProvider

cfg = tomllib.load(open(sys.argv[1], "rb"))
rows = list(csv.DictReader(open(sys.argv[2], newline="", encoding="utf-8")))
n_cases = int(sys.argv[3]) if len(sys.argv) > 3 else 5
repeats = int(sys.argv[4]) if len(sys.argv) > 4 else 20
q = cfg["question"]
question = Question(name=q["name"], type="noul", instructions=q["instructions"], criteria=q["criteria"])
prov = JevProvider(cfg["provider"]["model"], cfg["provider"]["base_url"], os.environ[cfg["provider"]["api_key_env"]])
pick = rows[:: max(1, len(rows) // n_cases)][:n_cases]
lat = []
for r in pick:
    vals = []
    for _ in range(repeats):
        t0 = time.time()
        a = prov.ask(r["text"], question)
        lat.append(time.time() - t0)
        if a.error is None:
            vals.append(a.p_yes)
    spread = (max(vals) - min(vals)) if vals else None
    print(f"{r['id']} label={r['label']} ok={len(vals)}/{repeats} distinct={len(set(vals))} "
          f"min={min(vals):.6f} max={max(vals):.6f} spread={spread:.2e}" if vals else f"{r['id']} all failed")
lat.sort()
print(f"latency seconds: median {statistics.median(lat):.3f}, p95 {lat[int(len(lat) * 0.95) - 1]:.3f}, n={len(lat)}")
