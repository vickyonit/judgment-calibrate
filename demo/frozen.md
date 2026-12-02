# Frozen before the test run

Written 2026-12-02 after the calibration run (2,310 cases, 120 positive, 0 failed) and before any test case was scored.

- `demo/results/scores.csv` sha256: `b4faaf32d1f837adb7bccf96c1b26afa01b3bf8fa9922ee801641b1654dff4c2`
- Analysis code: commit `40cf7e5`, unchanged since.
- Machine-readable copy: `demo/frozen.json`. After the test run, `scripts/check_frozen.py` confirms the final report uses exactly these thresholds.

| miss:false alarm | Cost-implied | Data-based | Bootstrap range (descriptive) | Near-optimal band |
|---|---|---|---|---|
| 1:1 | 0.5 | 0.6 | 0.455 to 0.805 | 0.415 to 0.805 |
| 5:1 | 0.1667 | 0.295 | 0.165 to 0.5006 | 0.155 to 0.5 |
| 15:1 | 0.0625 | 0.165 | 0.135 to 0.295 | 0.115 to 0.205 |
| 50:1 | 0.01961 | 0.065 | 0.055 to 0.175 | 0.055 to 0.085 |
