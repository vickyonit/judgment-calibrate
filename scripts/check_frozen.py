"""After the test run: confirm the final report used exactly the thresholds frozen before it. Exit 1 on any difference."""
import hashlib
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
fz = json.loads((root / "demo" / "frozen.json").read_text())
rep = json.loads((root / "demo" / "results" / "report" / "report.json").read_text())
bad = []
for key, want in fz["thresholds"].items():
    got = rep["thresholds"][key]
    pairs = [("data_based", want["data_based"], got["data_based"]["t"]),
             ("cost_implied", want["cost_implied"], got["cost_implied"]),
             ("range_lo", want["bootstrap_range"][0], got["bootstrap_range"][0]["t"]),
             ("range_hi", want["bootstrap_range"][1], got["bootstrap_range"][1]["t"]),
             ("band_lo", want["near_optimal_band"][0], got["near_optimal_band"][0]["t"]),
             ("band_hi", want["near_optimal_band"][1], got["near_optimal_band"][1]["t"])]
    for name, a, b in pairs:
        if a != b:
            bad.append(f"{key} {name}: frozen {a} vs final {b}")
cal_rows = [l for l in (root / "demo" / "results" / "scores.csv").read_text().splitlines()[1:] if ",calibrate," in l]
# scores.csv is written by the csv module, which ends lines with \r\n
cal_hash = hashlib.sha256(("\r\n".join(["id,split,label,p,status"] + sorted(cal_rows)) + "\r\n").encode()).hexdigest()
if cal_hash != fz["scores_sha256"]:
    bad.append(f"calibration scores changed: frozen {fz['scores_sha256']} vs now {cal_hash}")
print("frozen thresholds and calibration scores match" if not bad else "\n".join(bad))
sys.exit(1 if bad else 0)
