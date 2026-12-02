# Calibration report

Costs: a missed positive costs **15**, a false alarm costs **1** (`15:1`).

## Data

- Calibration split: 2310 scored, 120 positive, 2190 negative.
- Test split: 3080 scored, 160 positive, 2920 negative.
- Failed to score: 0 calibration, 0 test (0 of the failed test cases are positive).

## Threshold

- Threshold implied by your costs alone: **0.0625** (`false_alarm / (false_alarm + miss)`). This is the best threshold if the probabilities are perfectly calibrated.
- Data-based threshold: **0.165**, chosen on the calibration split.
- Bootstrap range of that threshold (descriptive, not a confidence interval): 0.135 to 0.295.
- Near-optimal band (calibration cost within one bootstrap standard error of the minimum): 0.115 to 0.205.
- The cost-implied threshold is **outside** the band: the probabilities are not behaving like calibrated probabilities at the decision point, and the data-based threshold is likely better.

![Cost curve](cost_curve.svg)

## Held-out result (3080 test cases)

Cost per 1,000 cases. Lower is better. The first number excludes failed cases; the second counts failed cases as predicted negative (the worst case for misses).

| Threshold | Value | FN | FP | Precision | Recall | Cost / 1,000 (excl. failed) | Cost / 1,000 (failed as negative) |
|---|---|---|---|---|---|---|---|
| Data-based | 0.165 | 10 | 113 | 0.570 | 0.938 | 85.4 | 85.4 |
| Cost-implied | 0.0625 | 4 | 323 | 0.326 | 0.975 | 124.4 | 124.4 |
| 0.5 (reference) | 0.5 | 23 | 20 | 0.873 | 0.856 | 118.5 | 118.5 |

**Primary contrast:** data-based minus cost-implied is **-39.0** cost per 1,000 cases (bootstrap range -65.9 to -13.6, re-choosing the threshold on every draw).
Reference: data-based minus 0.5 is -33.1 (range -75.3 to -1.9). This reference is expected to look good at a high miss cost and is not the headline.

## Cost-ratio sweep

| miss:false alarm | Cost-implied | Data-based | Band | Held-out cost/1,000 at data-based | at cost-implied |
|---|---|---|---|---|---|
| 1:1 | 0.5 | 0.6 | 0.415 to 0.805 | 13.6 | 14.0 |
| 5:1 | 0.1667 | 0.295 | 0.155 to 0.5 | 36.0 | 52.9 |
| 15:1 | 0.0625 | 0.165 | 0.115 to 0.205 | 85.4 | 124.4 |
| 50:1 | 0.01961 | 0.065 | 0.055 to 0.085 | 169.8 | 852.9 |

## Reliability (computed on the test split)

### Equal-width bins

ECE **0.0343**. A perfectly calibrated model at this sample size would show up to **0.0104** (95th percentile of 500 simulations). ECE is **above** that level, which is evidence of miscalibration.

![Equal-width bins](reliability_equal_width.svg)

| Bin | n | Positives | Mean predicted | Observed rate | 95% Wilson | |
|---|---|---|---|---|---|---|
| 0 | 2731 | 5 | 0.0288 | 0.0018 | 0.0008 to 0.0043 |  |
| 1 | 111 | 5 | 0.1379 | 0.0450 | 0.0194 to 0.1011 |  |
| 2 | 39 | 2 | 0.2328 | 0.0513 | 0.0142 to 0.1689 |  |
| 3 | 22 | 5 | 0.3259 | 0.2273 | 0.1012 to 0.4344 |  |
| 4 | 20 | 6 | 0.4315 | 0.3000 | 0.1455 to 0.5190 |  |
| 5 | 7 | 3 | 0.5329 | 0.4286 | 0.1582 to 0.7495 |  |
| 6 | 9 | 5 | 0.6344 | 0.5556 | 0.2667 to 0.8112 |  |
| 7 | 15 | 11 | 0.7480 | 0.7333 | 0.4805 to 0.8910 |  |
| 8 | 25 | 17 | 0.8508 | 0.6800 | 0.4841 to 0.8279 |  |
| 9 | 101 | 101 | 0.9624 | 1.0000 | 0.9634 to 1.0000 |  |

### Equal-mass bins (10 groups of equal size)

ECE **0.0318**. A perfectly calibrated model at this sample size would show up to **0.0118** (95th percentile of 500 simulations). ECE is **above** that level, which is evidence of miscalibration.

![Equal-mass bins (10 groups of equal size)](reliability_equal_mass.svg)

| Bin | n | Positives | Mean predicted | Observed rate | 95% Wilson | |
|---|---|---|---|---|---|---|
| 0 | 308 | 0 | 0.0105 | 0.0000 | 0.0000 to 0.0123 |  |
| 1 | 308 | 0 | 0.0200 | 0.0000 | 0.0000 to 0.0123 |  |
| 2 | 308 | 0 | 0.0200 | 0.0000 | 0.0000 to 0.0123 |  |
| 3 | 308 | 0 | 0.0200 | 0.0000 | 0.0000 to 0.0123 |  |
| 4 | 308 | 0 | 0.0227 | 0.0000 | 0.0000 to 0.0123 |  |
| 5 | 308 | 1 | 0.0300 | 0.0032 | 0.0006 to 0.0182 |  |
| 6 | 308 | 0 | 0.0313 | 0.0000 | 0.0000 to 0.0123 |  |
| 7 | 308 | 2 | 0.0426 | 0.0065 | 0.0018 to 0.0234 |  |
| 8 | 308 | 3 | 0.0726 | 0.0097 | 0.0033 to 0.0282 |  |
| 9 | 308 | 154 | 0.5680 | 0.5000 | 0.4445 to 0.5555 |  |

Brier score 0.01249 (always predicting the calibration base rate 0.0519 gives 0.04925). Lower is better.

## What this cannot tell you

- Whether your labels are right. Calibration is measured against the labels you supplied.
- Whether future traffic will look like this history. A threshold chosen under one base rate does not transfer to a very different one.
- Whether results hold after a model version change. Rerun when the model changes (the model string is recorded in `run.json`).
- Anything about calibration under a different question wording.
- Anything about cases unlike your sample.
- The bootstrap ranges are descriptive. A threshold chosen by minimising a step-shaped cost is not a standard bootstrap target, so they are not 95% confidence intervals.
