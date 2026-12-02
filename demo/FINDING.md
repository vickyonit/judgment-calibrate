# Finding

Run on 2026-12-02 with `jev-1.14.0`. Every number below is in `demo/results/report/report.md` and `report.json`, and the offline command in `demo/RUN.md` reproduces them. This describes one task, one dataset, one model version and one date. It is not a statement about Jev in general.

## One paragraph

We asked Jev whether a banking customer message reports money or card use they did not authorise. On 3,080 held-out test cases (160 positive), at a miss cost of 15 and a false alarm cost of 1,
the threshold implied by the costs alone (0.0625) cost 124.4 per 1,000 cases. A threshold chosen on 2,310 separate calibration cases (0.165, bootstrap range 0.135 to 0.295) cost 85.4,
a difference of -39.0 per 1,000 (bootstrap range -65.9 to -13.6). The gap comes from the low end: in the lowest probability bin (2,731 cases) Jev's mean probability was 2.9% and the observed positive rate was 0.18% (5 of 2,731).
Two cautions come with this. First, the result is not robust to how we drew the label: if `lost_or_stolen_card` messages count as positive, which matches our own question wording, the costs-only threshold lands inside the near-optimal band and the difference (-46.4 to +31.2) includes zero.
Second, Jev's answers vary slightly between calls (up to 0.05 on mid-range cases) and come in steps of 0.01, so a different draw gives slightly different numbers.

## Table (15:1, held-out, failed cases: none)

| Threshold | Value | False negatives | False alarms | Cost per 1,000 |
|---|---|---|---|---|
| Cost-implied (from costs alone) | 0.0625 | 4 | 323 | 124.4 |
| Data-based (chosen on calibration split) | 0.165 | 10 | 113 | 85.4 |
| 0.5 (reference only) | 0.5 | 23 | 20 | 118.5 |

Primary contrast (data-based minus cost-implied): -39.0 per 1,000, bootstrap range -65.9 to -13.6, re-choosing the threshold on every draw.
Reference (data-based minus 0.5): -33.1, range -75.3 to -1.9. The 0.5 comparison is expected to look good at a high miss cost, so we do not lead with it.

ECE (equal-width bins) 0.034, against 0.010 as the 95th percentile a perfectly calibrated model would show at this sample size.
Brier score 0.0125, against 0.0492 for always predicting the base rate. So Jev's probabilities are sharp and informative, and the probabilities in the low range read higher than the observed rates.

## Across cost ratios

| miss:false alarm | Cost-implied | Data-based | Held-out cost per 1,000 at data-based | at cost-implied |
|---|---|---|---|---|
| 1:1 | 0.5 | 0.6 | 13.6 | 14.0 |
| 5:1 | 0.1667 | 0.295 | 36.0 | 52.9 |
| 15:1 | 0.0625 | 0.165 | 85.4 | 124.4 |
| 50:1 | 0.0196 | 0.065 | 169.8 | 852.9 |

At 1:1 the costs alone were about as good as the data. At higher miss costs the gap grows, because the cost-implied threshold falls in the low range, where Jev's probabilities come in steps of 0.01 (the smallest value we saw was 0.01) and read higher than the observed rates.

## Caveats (all of them stand with the finding)

- BANKING77 is public and may have been in Jev's training data.
- The binary grouping is ours. BANKING77 labels are intents written for intent detection, not for this question. The most confident disagreements are mostly label or wording mismatches (see `demo/RUN.md`).
- The test base rate (5.19%) is an artefact of the dataset's 40 rows per intent, not a real traffic rate. The calibration set was built to the same rate.
- Jev responses vary between calls and one response per case is cached, so the result is conditional on that draw.
- The headline cost ratio of 15:1 is illustrative, not derived from any real cost.
- The bootstrap ranges are descriptive, not confidence intervals.
- The errors-by-intent look, the review of the 20 most confident wrong cases and the lost-or-stolen sensitivity run were done after seeing the test results and were not pre-registered. They do not change the headline.
- One dataset, one question, one model version, one date.

## What it shows about the tool

The method worked as intended on real responses: it found a gap between the costs-only threshold and the data-based one, attached uncertainty, and the sensitivity run shows why the label definition matters as much as the model.
The confident disagreements are a ready-made review queue (`--show-worst`), which is where we found the label and wording mismatches.
