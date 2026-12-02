# judgment-calibrate

**When a model says 0.8, does it mean 0.8 on your data, and where should your code draw the line?**

Give it labelled history and the cost of a miss versus a false alarm. It scores the cases through the model once, then shows a reliability diagram with intervals,
a threshold chosen from your costs, a threshold chosen from your data, and the cost of each on held-out cases. It says plainly when your sample is too small to conclude anything.
The first supported model is TypeSafe's [Jev](https://typesafe.ai). The core does not depend on it, so other providers can be added later.

Independent open-source project. Not affiliated with or endorsed by TypeSafe.

## What we found on a public dataset

On 3,080 held-out [BANKING77](https://github.com/PolyAI-LDN/task-specific-datasets) test cases (160 positive), asking `jev-1.14.0` whether a customer reports money or card use they did not authorise,
with a miss costing 15 and a false alarm costing 1:

| Threshold | Value | False negatives | False alarms | Cost per 1,000 cases |
|---|---|---|---|---|
| From your costs alone | 0.0625 | 4 | 323 | 124.4 |
| Chosen on 2,310 calibration cases | 0.165 | 10 | 113 | 85.4 |

The difference is -39.0 per 1,000 (bootstrap range -65.9 to -13.6). In the lowest probability bin (2,731 cases) Jev's mean probability was 2.9% and the observed rate was 0.18%.

Read the caveats before quoting this. The result is **not robust to how we drew the label**: counting `lost_or_stolen_card` messages as positive, which matches our own question wording,
puts the costs-only threshold inside the near-optimal band and the difference (-46.4 to +31.2) includes zero. Jev's answers also vary a little between calls, and they come in steps of 0.01.
Full write-up: [`demo/FINDING.md`](demo/FINDING.md). Run record: [`demo/RUN.md`](demo/RUN.md).

![Reliability, equal-mass bins](demo/results/report/reliability_equal_mass.svg)

Reproduce it with no API key and no network (about 30 seconds):

```bash
judgment-calibrate report --scores demo/results/scores.csv --config demo/config.toml --out report
```

## Install

Python 3.11 or newer. No runtime dependencies.

```bash
git clone https://github.com/vickyonit/judgment-calibrate && cd judgment-calibrate
python -m venv .venv && . .venv/bin/activate
pip install -e .
```

## Try it on your own data (about 5 minutes)

1. Put your key in the environment without it landing in your shell history:

   ```bash
   read -s TYPESAFE_API_KEY && export TYPESAFE_API_KEY
   ```

2. Prepare a CSV with `id`, `text` and `label` (`true`/`false`). A `split` column (`calibrate` or `test`) is optional. Without it the tool assigns a seeded 50/50 split and writes it to `splits.csv`.
3. Copy `examples/unauthorized.toml` and change the question wording and the costs.
4. See what it will cost, with no network:

   ```bash
   judgment-calibrate estimate --config my.toml --data my.csv
   ```

5. Run it. The first run asks you to confirm, because **the text of your cases is sent to the model provider**:

   ```bash
   judgment-calibrate run --config my.toml --data my.csv --out out --yes
   judgment-calibrate report --scores out/scores.csv --config my.toml --out out/report
   ```

6. Open `out/report/report.md`.

The repository includes a ready-made sample: `examples/sample.csv` (1,600 BANKING77 training rows, 80 positive) with `examples/unauthorized.toml`. A live run costs about three cents.

Every response is cached in `out/responses.jsonl`, so an interrupted run resumes without paying twice. Cases that fail are listed, never silently dropped.
The cache stores a fingerprint of each request and the answer, not the case text, but treat it as sensitive anyway.

## How to read the report

- **Cost-implied threshold.** If the probabilities are true probabilities, the best threshold is `false_alarm / (false_alarm + miss)`. At 15:1 that is 0.0625. No data needed.
- **Data-based threshold.** The threshold with the lowest cost on your calibration split. The bootstrap range and the near-optimal band show how well your data pins it down. They are descriptive, not confidence intervals.
- **If the cost-implied threshold is inside the band,** your costs alone give a good threshold on your data. That is a good outcome, not a failure of the tool.
- **Held-out cost** compares the thresholds on cases that were not used to choose them. The primary comparison is data-based against cost-implied. Comparing against 0.5 is shown for reference only.
- **ECE and the noise floor.** ECE is shown next to the value a perfectly calibrated model would reach by chance at your sample size, so small samples are not mistaken for miscalibration.
- **`--show-worst N`** lists the most confident wrong cases. In our demo that list is where the label and wording mismatches showed up, so use it to review your labels.

Methods and limits: [`docs/methods.md`](docs/methods.md).

## What this cannot tell you

- Whether your labels are right. Calibration is measured against the labels you supply, and the label definition can matter as much as the model (see the finding above).
- Whether future traffic will look like your history, or whether a threshold chosen under one base rate transfers to another.
- Whether results hold after a model version change. Pin a model version (we used `jev-1.14.0`) and rerun when it changes.
- Anything about a different question wording, or cases unlike your sample.
- Variation between calls. Jev 1.14.0 returned slightly different probabilities for the same input (spread up to 0.05 in a 20-call test of 5 cases). The tool caches one response per case.

With fewer than 30 positives or 30 negatives in the calibration split it refuses to recommend a threshold. With fewer than 100 positives it warns that the uncertainty is wide.

## Scope

In: yes/no (`noul`) questions with Jev, the report above, caching and resume, a spend cap (default $1 per run, with a running total kept in `~/.judgment-calibrate/spend.jsonl`).
Not yet: multi-class (`choice`) questions, recalibration, other providers, a browser viewer. See [`BACKLOG.md`](BACKLOG.md).
Other vendors' models do not return calibrated probabilities by default, so adding them is a research question and not only an adapter.

## Prior work

[Deußer et al.](https://arxiv.org/abs/2609.37647) evaluate `jev-1.13.0` on 37 datasets, report that its choice probabilities are well calibrated, and note that binary probabilities need tuned thresholds
(on UNFAIR-ToS, micro-F1 rose from 0.50 to 0.75). [Li et al.](https://arxiv.org/abs/2609.26550) study Jev as a judge with a confidence threshold frozen in advance, and give a recipe for validating thresholds locally.
This project does not claim to be first. What it adds is the same question on your own data, with a threshold taken from your own costs, with intervals and a noise floor.

## Adding a provider

Implement `ask(text, question) -> Answer` (see `src/judgment_calibrate/providers/base.py` and `jev.py`) and add a test against a mock server. The core never imports a vendor module.

## Development

```bash
pip install -e '.[dev]' && pytest
```

The tests use a local mock server. No test calls the real API and CI never receives a key.

## License and data

Code: Apache-2.0 ([`LICENSE`](LICENSE)). The demo uses BANKING77 (PolyAI, Casanueva et al., 2020, [arXiv:2003.04807](https://arxiv.org/abs/2003.04807)) under CC BY 4.0. See [`NOTICE`](NOTICE) for attribution and checksums.
