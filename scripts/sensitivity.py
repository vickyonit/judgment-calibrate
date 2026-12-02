"""Exploratory sensitivity check (NOT pre-registered, NOT the headline).

Relabels the existing scores with an alternative positive-intent set and reruns the same offline analysis.
No new model calls. Thresholds are re-chosen on the calibration split under the alternative labels.
Usage: sensitivity.py OUT_DIR [extra_intent ...]
"""
import csv
import sys
from pathlib import Path

from judgment_calibrate.data import read_scores
from judgment_calibrate.report import build_report

root = Path(__file__).resolve().parent.parent
BASE = {"card_payment_not_recognised", "cash_withdrawal_not_recognised",
        "direct_debit_payment_not_recognised", "compromised_card"}
out = Path(sys.argv[1])
positive = BASE | set(sys.argv[2:])
intent = {r["id"]: r["intent"] for r in csv.DictReader(open(root / "demo" / "splits.csv", newline="", encoding="utf-8"))}
rows = read_scores([str(root / "demo" / "results" / "scores.csv")])
for r in rows:
    r["label"] = 1 if intent[r["id"]] in positive else 0
res = build_report(rows, out, 15, 1, 20261202)
t = res["thresholds"]["15:1"]
h = res["held_out"]["15:1"]
nc = res["nested_contrast_headline"]
print("positive intents:", sorted(positive))
print("counts:", res["counts"])
print("t_c", t["cost_implied"], "data", t["data_based"]["t"], "range", [x["t"] for x in t["bootstrap_range"]],
      "band", [x["t"] for x in t["near_optimal_band"]], "implied inside band:", t["cost_implied_inside_band"])
for k in ("data_based", "cost_implied", "half"):
    print(k, "t", h[k]["threshold"]["t"], "FN", h[k]["fn"], "FP", h[k]["fp"], "cost/1000", round(h[k]["cost_per_1000_failed_excluded"], 1))
print("primary contrast range", nc["vs_cost_implied_per_1000"], "includes 0:", nc["includes_zero_vs_cost_implied"])
for v in ("equal_width", "equal_mass"):
    r = res["reliability"][v]
    print(v, "ECE", round(r["ece"], 4), "floor p95", round(r["noise_floor"]["p95"], 4), "above:", r["above_noise_floor"])
