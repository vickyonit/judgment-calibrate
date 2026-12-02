# Run record

All times UTC, 2026-12-02. Model requested: `jev-1.14.0`; model returned by the API: `jev-1.14.0`.

## G1: dev run and API checks (not part of any reported number)

Dev set: 100 train rows (50 positive, 50 negative) outside the calibration sample. Wording revision 0, no revisions made
(no errors, refusals or misreadings were visible; nothing about dev calibration or cost was used to change the wording).

| Check | Result |
|---|---|
| One-call probe | status 200, 0.36 s. Top-level keys `answers`, `model`, `usage`. Answer keys `type`, `noul`. Case text not echoed. Header `x-typesafe-request-id` present. |
| Dev run (100 requests, concurrency 8) | 100 ok, 0 failed, 0 retries, 3.9 s, $0.0016. Mean input tokens 383.8 (min 373, max 413). |
| Dev p by label | positives: min 0.09, median 0.96, max 0.99. Negatives: min 0.01, median 0.03, max 0.17. |
| Precision of p | 31 distinct values in 100 responses. Every value is a multiple of 0.01. |
| Determinism (5 cases x 20 repeats, 100 calls) | Not deterministic. Distinct values per case: 1, 6, 5, 2, 2. Spread (max minus min): 0, 0.05, 0.05, 0.01, 0.01. |
| Latency (100 repeat calls) | median 0.291 s, p95 0.395 s |
| Rate limiting | no 429 in 200 live calls, so no `Retry-After` observed |

Consequences recorded before any calibration data exists:
- The finding is conditional on the single response cached per case. A second run would give slightly different probabilities. The report and README say so.
- With p in steps of 0.01 there are at most 101 distinct values, so ties are common. The lower-median tie rule in PLAN.md section 5 applies.

Spend so far: the ledger records $0.0016 for the dev run. The 100 determinism calls bypass the runner and are not in the ledger; at about 384 tokens each they cost about $0.0016. Total about $0.003 of the $1.00 cap.

## G2a: calibration run (2026-12-02)

2,310 requests, 0 failed, 0 retries, 86 s, $0.0370. Scores sha256 `b4faaf32d1f837adb7bccf96c1b26afa01b3bf8fa9922ee801641b1654dff4c2` (see `demo/frozen.md`).
Thresholds were frozen from this run alone (commit `2da43c5`) before any test case was scored.

## G2b: test run (2026-12-02, approved by the owner with the frozen thresholds and hash quoted)

3,080 requests, 0 failed, 0 retries, 125 s, $0.0492. Model returned by the API: `jev-1.14.0`. Tool commit at run time `48f7ea2`.
`scripts/check_frozen.py` confirms the final report used exactly the frozen thresholds and the unchanged calibration scores.
Report: `demo/results/report/` (`report.md`, `report.json`, three SVG diagrams). Reproduce with no key:

    judgment-calibrate report --scores demo/results/scores.csv --config demo/config.toml --out report

Cumulative spend: ledger $0.0878 (dev, calibration, test) plus about $0.0016 for the unmetered determinism calls, about $0.09 of the $1.00 cap.

## Deviations from `demo/analysis-plan.md`

None. The analysis code, wording, splits, costs and thresholds are as committed.

## Exploratory analyses (NOT pre-registered, never the headline)

1. **Errors by intent** (labels only). At the data-based threshold 0.165 the 113 false alarms come mostly from `transaction_charged_twice` (27),
   `lost_or_stolen_card` (23) and `extra_charge_on_statement` (13). At 0.5, 16 of 20 false alarms are `lost_or_stolen_card`.
2. **The 20 most confident wrong test cases** (looked at once, after the run). Eight are `lost_or_stolen_card` messages such as "someone stole my card" with p 0.81 to 0.87 (labelled negative by our grouping), one is an `extra_charge_on_statement` message (p 0.79), and several of the confident misses are messages like "How do I freeze my card?" that BANKING77 labels `compromised_card` but that make no unauthorised-use claim.
   So part of the apparent error comes from the mismatch between our binary label and the question wording, not only from the model. No label in the headline was changed.
3. **Sensitivity** (`scripts/sensitivity.py`, output in `demo/results/sensitivity_plus_lost_or_stolen/`, no new model calls): counting `lost_or_stolen_card` as positive (5 intents; 150 calibration and 200 test positives),
   thresholds re-chosen on the calibration split. Result at 15:1: data-based 0.085, cost-implied 0.0625 inside the near-optimal band, held-out cost 163.0 versus 184.1 per 1,000,
   nested bootstrap range of the difference -46.4 to +31.2 (includes 0). ECE is still above the noise floor (0.0286 versus 0.0104).

## G2c: live check of the README path (2026-12-02, approved by the owner)

Fresh clone, new virtualenv, `examples/unauthorized.toml` with `examples/sample.csv` (1,600 train rows disjoint from the demo splits; 800 calibration and 800 test, 40 positive in each).
Clone to finished report: 66 s (6 s setup, 57 s for 1,600 requests, a few seconds for the report). 1,600 scored, 0 failed, $0.0257 (the estimate was $0.0253).
The report carried the "only 40 positives" warning. On this small disjoint sample the data-based threshold was 0.145 (bootstrap range 0.135 to 0.405) and the cost-implied threshold 0.0625 was outside the near-optimal band.
This is a smoke test of the tool, not a replication of the finding, and it is not used in any claim.
Exact-value key scan (counts only, key never printed): 0 matches in the full git history, tracked files, demo/, examples/, the dev and cache outputs, the G2c clone outputs and the spend ledger.
Cumulative spend: about $0.115 of the $1.00 cap.
