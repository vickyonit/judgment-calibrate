# Methods and limits

Every number in a report comes from the methods below. They are fixed in advance so they cannot drift while you look at results.
The code is `src/judgment_calibrate/stats.py` and `report.py`.

## Setup

- A case has a text and a true yes/no label. The model returns a probability of yes, `p`, for each case.
- "Predict positive" means `p >= t` for a threshold `t`.
- You give a cost for a **miss** (a positive predicted negative) and a cost for a **false alarm** (a negative predicted positive). Both are positive integers.
- Cases are split into a **calibration** split (used to choose a threshold) and a **test** split (used only to evaluate it).
  If your file has no `split` column, the tool assigns a seeded 50/50 split stratified by label and writes it to `splits.csv`.

## Cost-implied threshold

If `p` is a true probability, predicting positive is the cheaper choice exactly when `p * miss >= (1 - p) * false_alarm`, which gives

    t_c = false_alarm / (false_alarm + miss)

At 15:1 that is 0.0625. This needs no data. The question the tool answers is whether it holds on yours.

## Reliability diagrams

Two views of the same cases, computed on the test split (on the calibration split when there is no test split):
- 10 equal-width bins `[i/10, (i+1)/10)`, the last bin closed.
- 10 equal-mass bins: cases sorted by `(p, id)` and cut into 10 groups of nearly equal size. This view matters because at a low cost-implied threshold most cases fall in the first equal-width bin.

Each point is a bin: mean predicted `p` on the x axis, observed positive rate on the y axis, with a 95% Wilson interval (z = 1.959964).
Points near the dashed diagonal mean the probabilities are calibrated. Bins with fewer than 5 cases are hollow and flagged.

## ECE and the noise floor

ECE is the sum over non-empty bins of (bin size / N) x |mean `p` minus observed rate|.
ECE is biased upward at small N, so a raw number is hard to read. The report therefore shows the **noise floor**: it redraws every label as a coin flip with the model's own `p`
(500 times, same cases, same bins) and reports the 95th percentile ECE. If your observed ECE is above that, it is evidence of miscalibration.
If it is below, you have no evidence of miscalibration at this sample size. That does not prove calibration.
We do not report an interval for ECE.

## Choosing a threshold from your data

On the calibration split, the cost of a threshold is `miss x FN + false_alarm x FP`. Candidates are the midpoints between consecutive distinct `p` values, plus 0 (predict all) and "predict none".
The cheapest candidate wins. When several tie, the lower median of the tied thresholds is used, which is always one of them.

- **Bootstrap range.** The calibration cases are resampled 2,000 times and the best threshold is recomputed each time. The 2.5th and 97.5th percentiles are reported.
  This is descriptive. A minimum of a step-shaped cost is not a standard bootstrap target, so this is **not** a 95% confidence interval.
- **Near-optimal band.** The thresholds whose calibration cost is within one bootstrap standard error of the minimum cost. The standard error is the standard deviation, across the resamples, of the minimum cost.
- If `t_c` falls inside the band, the report says your costs alone give a good threshold on this data.

## Held-out evaluation

On the test split the report shows cost per 1,000 cases at the data-based threshold, at `t_c`, and at 0.5, with false negatives, false positives, precision and recall.

- **Primary contrast:** data-based minus cost-implied. This measures what miscalibration costs at the decision point.
- **Reference contrast:** each versus 0.5. At a high miss cost this is expected to look good for almost any model, so it is never the headline.
- **Range for the contrast:** a nested bootstrap. On each of 2,000 draws it resamples the calibration cases and re-chooses the threshold, resamples the test cases, and records the cost difference on that test resample.
  The 2.5th and 97.5th percentiles are reported. "About the same cost" means this range includes 0.
- **Failures.** Cases that failed to score are listed. Held-out cost is shown excluding them and counting them as predicted negative (the worst case for misses).

## Minimum data

- Fewer than 30 positives or fewer than 30 negatives in the calibration split: no recommendation (exit code 3). The message says how many calibration cases you would need at your base rate.
- Fewer than 100 positives: results are produced with a warning that the uncertainty is wide.
- No test split: diagrams and ECE only, and no cost claim.

## What this cannot tell you

- Whether your labels are right. Calibration is measured against the labels you supply.
- Whether future traffic will look like this history. A threshold chosen under one base rate does not transfer to a very different one.
- Whether results hold after a model version change. Rerun when the model changes. The model string the API returned is stored in `run.json`.
- Anything about calibration under a different question wording.
- Anything about cases unlike your sample.
- Variation between calls. Some models, including Jev 1.14.0, return slightly different probabilities for the same input. The tool caches one response per case, so a report is conditional on that response.

## Planned: choice questions (not built)

For a multi-class question the plan is top-label calibration (confidence = the largest returned probability, outcome = whether that label is the true one) with the same bins, ECE and noise floor,
plus a one-vs-rest threshold analysis for one chosen class using that class's probability. The CLI currently refuses `choice` questions with a clear message.
