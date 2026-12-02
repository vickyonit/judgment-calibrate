# Claims ledger

Every factual claim in the README and the finding, with where it comes from and when it was verified. A claim without evidence does not ship.

| Claim | Evidence | Verified |
|---|---|---|
| `POST https://api.typesafe.ai/v1/systemone`, Bearer auth, `noul` returns `{type, noul}` with a number from 0 to 1 | TypeSafe docs (docs.typesafe.ai/api, /primitives/noul.md) and a live probe, `scripts/probe.py`, shape recorded in `demo/RUN.md` | 2026-12-02 |
| Jev price is $0.042 per million input tokens, output free | docs.typesafe.ai/models. Actual spend per request matches: 100 requests cost $0.0016 | 2026-12-02 |
| Jev 1.14.0 is not deterministic: same input, up to 6 distinct values, spread up to 0.05 | `scripts/determinism_check.py`, 5 cases x 20 repeats, results in `demo/RUN.md` | 2026-12-02 |
| All 5,390 returned probabilities are multiples of 0.01, smallest 0.01, largest 0.99, 89 distinct values | computed from `demo/results/scores.csv` | 2026-12-02 |
| Median latency 0.29 s, no rate limiting at concurrency 8 | `demo/RUN.md` (200 live calls), run times in `demo/results/run.json` | 2026-12-02 |
| BANKING77 is CC BY 4.0, 10,003 train and 3,080 test rows, 40 test rows per intent | source repository LICENSE, HF dataset card, counts computed from the downloaded files, checksums in `NOTICE` | 2026-12-02 |
| Positive grouping and sizes (k = 4, 120 and 160 positives, 5.19%) | `demo/grouping.md` (committed before any model call), `demo/splits.csv`, `demo/splits.sha256` | 2026-12-02 |
| Thresholds were fixed before the test run | `demo/frozen.md`, `demo/frozen.json`, commit `2da43c5`, `scripts/check_frozen.py` passes | 2026-12-02 |
| Held-out numbers (cost 124.4 vs 85.4, FN/FP, ranges, ECE, Brier, lowest-bin 2.9% vs 0.18%) | `demo/results/report/report.json`, produced by the code from `demo/results/scores.csv` | 2026-12-02 |
| Sensitivity with `lost_or_stolen_card` positive (163.0 vs 184.1, range -46.4 to +31.2) | `scripts/sensitivity.py`, `demo/results/sensitivity_plus_lost_or_stolen/report.json`. Exploratory, not pre-registered | 2026-12-02 |
| Errors by intent and the confident wrong cases | computed from `demo/results/scores.csv` and `demo/splits.csv`; listed in `demo/RUN.md`. Exploratory | 2026-12-02 |
| Deußer et al. evaluate jev-1.13.0 on 37 datasets, choice probabilities "well calibrated", binary probabilities "need tuned thresholds", UNFAIR-ToS micro-F1 0.50 to 0.75 | abstract of arXiv:2609.37647 (v2, revised 2026-10-29), read 2026-12-02 | 2026-12-02 |
| Li et al. study Jev as a judge with a threshold "frozen in advance" and a recipe "for validating thresholds locally" | abstract of arXiv:2609.26550 (v6, revised 2026-10-29), read 2026-12-02 | 2026-12-02 |
| The cost-implied threshold is `false_alarm / (false_alarm + miss)` | derivation in `docs/methods.md`; unit test `test_cost_implied_threshold` | 2026-12-02 |
| Total spend for everything is about $0.09 | spend ledger and `demo/RUN.md` | 2026-12-02 |
| Not affiliated with TypeSafe | the author's statement | 2026-12-02 |

## Not claimed

That Jev is or is not calibrated in general; that the demo result transfers to any other data; that the bootstrap ranges are confidence intervals; that other models can be calibrated the same way.
