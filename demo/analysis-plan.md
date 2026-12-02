# Analysis plan (committed before the calibration run and before any test case is scored)

Date: 2026-12-02. Analysis code frozen at commit `40cf7e5`. Any change to the analysis after this commit is a deviation and goes in the
"Deviations" section of `demo/RUN.md`. Nothing is changed silently.

## What we publish

We publish whatever the real run shows, including a null result or an unflattering one. The finding describes this task, this sample,
this model version and this date. It does not say that Jev is or is not calibrated in general.

## Data and splits (all fixed by `scripts/make_demo_split.py`, `demo/splits.csv`, `demo/splits.sha256`)

- BANKING77, CC BY 4.0. Positive intents and reasons: `demo/grouping.md` (k = 4, committed before any split or model call).
- Calibration: 30 train rows per intent, 2,310 rows, 120 positives (5.19%). Test: all 3,080 official test rows, 160 positives (5.19%). Same prior by construction.
- Dev: 100 other train rows, used only for API checks (`demo/RUN.md`). Not in any reported number.
- No exact text appears in both calibration and test (checked, 0 duplicates).

## Question wording (final: revision 0, no revisions made)

`demo/config.toml`. Instructions: "Is the customer saying that money was taken from their account, or that their card or account was used or accessed,
without their knowledge or permission?" The criteria text is in the config. The case text is sent as the `state`, unmodified.

## Model and calls

`jev-1.14.0`, one request per case, concurrency 8, one response cached per case. Jev is not deterministic (see `demo/RUN.md`), so all
results are conditional on the cached draw.

## Costs

Headline ratio 15:1 (a missed unauthorised-use report costs 15, a false alarm costs 1). This ratio is illustrative. It was carried over from the author's
Silenz project and is not derived from any real cost of fraud or review. The report always shows a sweep over 1:1, 5:1, 15:1 and 50:1.

## Statistics

As specified in `PLAN.md` section 5 and implemented in `src/judgment_calibrate/stats.py` at the frozen commit:
- Reliability: 10 equal-width bins and 10 equal-mass bins, Wilson 95% intervals, evaluated on the test split.
- ECE with a noise floor (500 simulated draws, 95th percentile). Brier with the calibration base rate as reference.
- Cost-implied threshold `false_alarm / (false_alarm + miss)`. Data-based threshold = minimum calibration cost, lower-median tie rule, candidates are midpoints between distinct p values plus 0 and predict-none.
- Bootstrap (2,000 draws) for the threshold range and the near-optimal band. These are descriptive, not confidence intervals.
- Held-out: cost per 1,000 cases at the data-based threshold, the cost-implied threshold, and 0.5. Primary contrast = data-based minus cost-implied, with a nested bootstrap (2,000 draws) that re-chooses the threshold on every draw.
- "About the same cost" means the nested bootstrap range of the primary contrast includes 0.
- Failed cases are shown two ways: excluded, and counted as predicted negative.
- Seed 20261202; each analysis seeds its own generator.

## Order of operations (this is what freezes the analysis)

1. Done: grouping, splits, dev run, this plan.
2. Run the calibration set only. Compute the data-based thresholds for 1:1, 5:1, 15:1 and 50:1. Commit them with the sha256 of `demo/results/scores.csv`. (File `demo/frozen.md`.)
3. Only then request approval for the test run, quoting those thresholds and the hash. Score the test set once.

## Caveats that will appear with the finding

- BANKING77 is public and may have been seen during training.
- The binary grouping is ours. The labels were written for intent detection. `compromised_card` is the least clear-cut positive.
- The test base rate (5.19%) is an artefact of 40 rows per intent, not a real traffic rate.
- Jev responses vary between calls, and probabilities come in steps of 0.01.
- One dataset, one question, one model version, one date.
- 15:1 is illustrative.

## Deviations

(none yet)
