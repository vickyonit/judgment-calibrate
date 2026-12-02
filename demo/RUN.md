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
