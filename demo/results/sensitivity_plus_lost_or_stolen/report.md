# Calibration report

Costs: a missed positive costs **15**, a false alarm costs **1** (`15:1`).

## Data

- Calibration split: 2310 scored, 150 positive, 2160 negative.
- Test split: 3080 scored, 200 positive, 2880 negative.
- Failed to score: 0 calibration, 0 test (0 of the failed test cases are positive).

## Threshold

- Threshold implied by your costs alone: **0.0625** (`false_alarm / (false_alarm + miss)`). This is the best threshold if the probabilities are perfectly calibrated.
- Data-based threshold: **0.085**, chosen on the calibration split.
- Bootstrap range of that threshold (descriptive, not a confidence interval): 0.055 to 0.205.
- Near-optimal band (calibration cost within one bootstrap standard error of the minimum): 0.055 to 0.205.
- The cost-implied threshold is inside the band: **on this data, your costs alone give a good threshold.**

![Cost curve](cost_curve.svg)

## Held-out result (3080 test cases)

Cost per 1,000 cases. Lower is better. The first number excludes failed cases; the second counts failed cases as predicted negative (the worst case for misses).

| Threshold | Value | FN | FP | Precision | Recall | Cost / 1,000 (excl. failed) | Cost / 1,000 (failed as negative) |
|---|---|---|---|---|---|---|---|
| Data-based | 0.085 | 20 | 202 | 0.471 | 0.900 | 163.0 | 163.0 |
| Cost-implied | 0.0625 | 18 | 297 | 0.380 | 0.910 | 184.1 | 184.1 |
| 0.5 (reference) | 0.5 | 47 | 4 | 0.975 | 0.765 | 230.2 | 230.2 |

**Primary contrast:** data-based minus cost-implied is **-21.1** cost per 1,000 cases (bootstrap range -46.4 to +31.2, re-choosing the threshold on every draw).
The range includes 0, so on this data the two thresholds cost about the same.
Reference: data-based minus 0.5 is -67.2 (range -114.3 to +9.7). This reference is expected to look good at a high miss cost and is not the headline.

## Cost-ratio sweep

| miss:false alarm | Cost-implied | Data-based | Band | Held-out cost/1,000 at data-based | at cost-implied |
|---|---|---|---|---|---|
| 1:1 | 0.5 | 0.48 | 0.345 to 0.75 | 17.2 | 16.6 |
| 5:1 | 0.1667 | 0.295 | 0.135 to 0.525 | 58.1 | 73.1 |
| 15:1 | 0.0625 | 0.085 | 0.055 to 0.205 | 163.0 | 184.1 |
| 50:1 | 0.01961 | 0.035 | 0.035 to 0.055 | 314.0 | 839.9 |

## Reliability (computed on the test split)

### Equal-width bins

ECE **0.0286**. A perfectly calibrated model at this sample size would show up to **0.0104** (95th percentile of 500 simulations). ECE is **above** that level, which is evidence of miscalibration.

![Equal-width bins](reliability_equal_width.svg)

| Bin | n | Positives | Mean predicted | Observed rate | 95% Wilson | |
|---|---|---|---|---|---|---|
| 0 | 2731 | 21 | 0.0288 | 0.0077 | 0.0050 to 0.0117 |  |
| 1 | 111 | 6 | 0.1379 | 0.0541 | 0.0250 to 0.1129 |  |
| 2 | 39 | 3 | 0.2328 | 0.0769 | 0.0265 to 0.2032 |  |
| 3 | 22 | 8 | 0.3259 | 0.3636 | 0.1973 to 0.5705 |  |
| 4 | 20 | 9 | 0.4315 | 0.4500 | 0.2582 to 0.6579 |  |
| 5 | 7 | 6 | 0.5329 | 0.8571 | 0.4869 to 0.9743 |  |
| 6 | 9 | 7 | 0.6344 | 0.7778 | 0.4526 to 0.9368 |  |
| 7 | 15 | 14 | 0.7480 | 0.9333 | 0.7018 to 0.9881 |  |
| 8 | 25 | 25 | 0.8508 | 1.0000 | 0.8668 to 1.0000 |  |
| 9 | 101 | 101 | 0.9624 | 1.0000 | 0.9634 to 1.0000 |  |

### Equal-mass bins (10 groups of equal size)

ECE **0.0202**. A perfectly calibrated model at this sample size would show up to **0.0118** (95th percentile of 500 simulations). ECE is **above** that level, which is evidence of miscalibration.

![Equal-mass bins (10 groups of equal size)](reliability_equal_mass.svg)

| Bin | n | Positives | Mean predicted | Observed rate | 95% Wilson | |
|---|---|---|---|---|---|---|
| 0 | 308 | 0 | 0.0105 | 0.0000 | 0.0000 to 0.0123 |  |
| 1 | 308 | 0 | 0.0200 | 0.0000 | 0.0000 to 0.0123 |  |
| 2 | 308 | 0 | 0.0200 | 0.0000 | 0.0000 to 0.0123 |  |
| 3 | 308 | 0 | 0.0200 | 0.0000 | 0.0000 to 0.0123 |  |
| 4 | 308 | 0 | 0.0227 | 0.0000 | 0.0000 to 0.0123 |  |
| 5 | 308 | 4 | 0.0300 | 0.0130 | 0.0051 to 0.0329 |  |
| 6 | 308 | 2 | 0.0313 | 0.0065 | 0.0018 to 0.0234 |  |
| 7 | 308 | 11 | 0.0426 | 0.0357 | 0.0201 to 0.0628 |  |
| 8 | 308 | 6 | 0.0726 | 0.0195 | 0.0090 to 0.0418 |  |
| 9 | 308 | 177 | 0.5680 | 0.5747 | 0.5189 to 0.6286 |  |

Brier score 0.01558 (always predicting the calibration base rate 0.0649 gives 0.06072). Lower is better.

## What this cannot tell you

- Whether your labels are right. Calibration is measured against the labels you supplied.
- Whether future traffic will look like this history. A threshold chosen under one base rate does not transfer to a very different one.
- Whether results hold after a model version change. Rerun when the model changes (the model string is recorded in `run.json`).
- Anything about calibration under a different question wording.
- Anything about cases unlike your sample.
- The bootstrap ranges are descriptive. A threshold chosen by minimising a step-shaped cost is not a standard bootstrap target, so they are not 95% confidence intervals.
