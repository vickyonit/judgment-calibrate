# judgment-calibrate: implementation plan (v3)

Status: implemented through the demo run (2026-12-02). Gates G1, G2a and G2b were approved and used. Waiting on G2c (live run of examples/) and G3 (publish). Nothing is pushed or posted.
Owner: Vignesh. Plan date: 2026-12-02. Name: `judgment-calibrate` (D1, settled).

## 0. Goal and test of done

**The one question the tool answers:** "When a probabilistic model says 0.8, does it mean 0.8 on my data,
and where should my code draw the line?"

**First model:** TypeSafe's Jev. The core is provider-neutral, but only the Jev provider ships in the MVP.

**Why it exists:** the follow-up email to TypeSafe needs a useful, small, honest tool and one real finding.
It prototypes the "private calibration evals" item in Days 31 to 60 of the First 90 Days memo.

**What the tool is, said plainly.** If a model's probabilities are well calibrated, the right threshold
follows from your costs alone: `false_alarm / (false_alarm + miss)`. This tool tests whether that holds on
your data, tells you the cost of being wrong about it, and gives you a data-based threshold when it does not.
Often the honest output is "your costs alone are good enough here." That is a useful answer.

**Goal test.** Every milestone is checked against this. A task that does not help it pass goes to `BACKLOG.md`.

> A stranger with a labelled CSV and a Jev key can, in under 5 minutes of their own time, run the commands in the
> README and get: a reliability diagram with intervals, the threshold implied by their costs, a data-based
> threshold with a descriptive range, the held-out cost of each compared, and a plain warning when their sample is
> too small to conclude anything. A reader with no key can reproduce the published finding offline with one command.

**Definition of done (all must be true):**
1. The goal test passes from a fresh clone in a fresh virtualenv, following only the README, timed.
2. The demo finding comes from one recorded run. Every number in the README, the finding and the email draft traces
   to a file in the repo (claims ledger, section 9).
3. All tests pass. A pattern-based secret scan by Claude, plus an exact-value scan run by the owner (section 8), over the working tree, the full git history, `out/` and `demo/results/` finds no key.
4. `grep -rn '—' README.md docs demo examples src` returns nothing, and the email draft has none (voice rule: no em dashes as connectors). The email draft lives outside the repo.
5. The owner has approved in writing each gate in section 8 that was crossed.

## 1. Decisions made (do not reopen without the owner)

| Topic | Decision |
|---|---|
| D1 Name | **Settled by the owner on 2026-12-02: `judgment-calibrate`** (package `judgment_calibrate`, CLI `judgment-calibrate`). Reason: TypeSafe's own post "Don't Call It a Decision Model" prefers "judgment". The local folder is not renamed. |
| Languages | Python 3.11+ only, zero runtime dependencies. No TypeScript. |
| Interface | CLI first. Library API is the same modules, documented but not promised stable. |
| Models | Jev only in the MVP. A small provider interface exists so others can be added later. The `base_url`, model id and key env var are configurable. We make no claim about gateways because we do not test them. |
| Key | `TYPESAFE_API_KEY` from the environment only. Never in config files, args, logs, caches, chat or CI. |
| Costs | Positive integers `miss` and `false_alarm`. Headline ratio 15:1 (carried over from Silenz as an illustration, not derived for fraud reports; `analysis-plan.md` says so). An offline sweep over 1:1, 5:1, 15:1 and 50:1 is always shown. |
| Demo result | We publish whatever the real run shows. |
| Spend | Per-run cap in code (`max_spend_usd`, default 1.0). Cumulative spend is recorded in a ledger outside the repo, `~/.judgment-calibrate/spend.jsonl`, and the owner cap for development and the demo is $1 in total. |
| Peach data | Never use Peach customer data or any Peach conversation text, not even for dev or smoke tests. Only public datasets with a recorded license. |
| License | Apache-2.0 for the code, matching mcp-schema-bridge. The dataset keeps its own license and attribution (`NOTICE`). |
| Voice | Plain, specific, no hype, no em dashes as connectors (`~/workspace/vickyonit/AGENTS.md`). |
| Public data download | Downloading the public demo dataset from its canonical source is allowed without a gate, because no private data and no key is involved. |

## 2. Scope

### In the MVP (needed for the goal test)
- `noul` (yes/no) questions with Jev: estimate, run, report.
- Reliability diagram (two views), ECE with a noise floor, Brier, cost-based threshold analysis, held-out evaluation.
- Cache, resume, spend cap, retries, key hygiene.
- The demo study, `FINDING.md`, `examples/`, README, claims ledger.

### Stretch, in this order, only after the definition of done is met
- S1. Static playground that views a `report.json` and SVG (no recompute, no key, no network). Built only after done. This was in the owner's default design and was moved here on review because it is not needed for the goal test and it is the most likely thing to cause a slip.
- S2. `choice` questions: top-label calibration and one-vs-rest for a target class (the design is in `docs/methods.md`; the CLI says "not supported yet" until built).
- S3. A JavaScript port of the statistics with golden tests.

### Non-goals
Recalibration (Platt, isotonic, temperature), other vendors in the MVP, `score` and `box` questions, a hosted service,
dashboards, drift monitoring, prompt optimisation, calling Jev from a browser, any general claim that Jev is or is not calibrated.

## 3. API facts

Source: TypeSafe official docs (`docs.typesafe.ai/api`, `/primitives/choice.md`, `/noul.md`, `/score.md`, `/models`, `/api/errors.md`), read 2026-12-02 by a research subagent.
The G1 smoke test re-checks each item against a real response before anything depends on it.

- `POST https://api.typesafe.ai/v1/systemone`, header `Authorization: Bearer <key>`.
- Body: `{"model", "state", "questions": {"<name>": {...}}}`. `state` may be a string, object or array.
- `noul` question: `{"type":"noul","instructions":"...","criteria":{"true":"...","false":"..."}}`; `criteria` and `instructions` are optional.
  Answer: `{"type":"noul","noul":<0..1>}`. One yes-probability, no confidence, no per-option probabilities.
- `choice`: `criteria` maps option name to description (1 to 255). Answer has `choice`, `confidence`, `probabilities` (stretch S2).
- Top level: `model`, `answers`, `usage` with `input_tokens` and `output_tokens`. No request id documented.
- Model ids: `jev-latest`, `jev-preview`, `jev-1.14.0`, `jev-1.13.0`. `jev-latest` moves. The demo pins `jev-1.14.0` and records the `model` string the API returns.
- Price: $0.042 per million input tokens, output free.
- Errors: 429 and 529 mean back off and retry. Also 400, 401, 413 (body over 32 MiB), 415, 422.
- No published numeric rate limit. A third-party paper ran about 1,100 requests per minute at 32 concurrent connections.
- Context: 64k per request, 32k per question.

**G1 results (2026-12-02, live, `jev-1.14.0`; details in `demo/RUN.md`):**
- U1 settled: a real `noul` response matches the documented shape (`model`, `answers.<name>.{type, noul}`, `usage`). Not a blocker.
- U2 settled, and it matters: **responses are not deterministic.** The same input returned up to 6 distinct values (spread 0.05 on mid-range cases, 0 to 0.01 on clear ones). Probabilities are multiples of 0.01. The finding is therefore conditional on the cached draw, and the report must say so.
- U3 not observed: no 429 in 200 live calls, so `Retry-After` was never seen.
- U4 not observed: 0 failures and 0 odd shapes in 200 calls.
- U5 settled: median latency 0.29 s, p95 0.40 s; concurrency 8 ran 100 requests in 3.9 s with no rate limiting.
- U6 settled: the response does not echo the case text.
- Extra: the response carries an undocumented `x-typesafe-request-id` header, now stored in the cache.
- Extra: real input is about 384 tokens per request, about 2.5x the first estimate, because of provider-side wrapping. The estimator now includes a measured fixed overhead.

## 4. Architecture

### 4.1 Layout

```
PLAN.md  BACKLOG.md  LICENSE  NOTICE  README.md  pyproject.toml  .gitignore
src/<pkg>/
  cli.py  config.py  data.py  cache.py  runner.py  stats.py  report.py  svg.py
  providers/base.py  providers/jev.py
tests/  tests/fixtures/
scripts/fetch_banking77.py  scripts/make_demo_split.py
examples/sample.csv  examples/unauthorized.toml
demo/analysis-plan.md  demo/RUN.md  demo/FINDING.md  demo/results/
docs/claims.md  docs/methods.md   # methods.md includes the limits section
```

`<pkg>` is `judgment_calibrate` unless D1 changes it. `DECISIONS.md` is not used; decisions live in section 1 of this plan.

### 4.2 Provider interface

```python
class Provider(Protocol):
    name: str
    def ask(self, text: str, question: Question) -> Answer: ...
# Answer: p_yes, model_resolved, input_tokens, output_tokens, raw, or error (kind, status, code)
```

A value is accepted as a probability only if `type(x) in (int, float)`, it is finite, and `0 <= x <= 1`. Booleans, NaN and strings are errors.

### 4.3 Input and config

Cases file (CSV or JSONL): `id`, `text`, `label`, optional `split` (`calibrate` or `test`).
- `noul` labels: `true/false`, `1/0`, `yes/no`, case-insensitive. Anything else is a hard error naming the row.
- Duplicate ids, empty text and missing labels are hard errors. Duplicate texts with different labels are a warning.
- **If `split` is absent**, the tool assigns a seeded, label-stratified 50/50 split, writes it to `out/splits.csv`, and the report says so.
- Rows are sorted by `id` using plain code-point string order before any resampling, so results do not depend on completion order.

Config (TOML, parsed with `tomllib`):

```toml
[question]
type = "noul"
name = "reports_unauthorized"
instructions = "..."
[provider]
name = "jev"
model = "jev-1.14.0"
base_url = "https://api.typesafe.ai/v1/systemone"
api_key_env = "TYPESAFE_API_KEY"
[costs]
miss = 15
false_alarm = 1
[run]
concurrency = 8
max_spend_usd = 1.0
seed = 20261202
```

`report --costs` overrides `[costs]` when given and the override is printed in the report.

### 4.4 Cache and resume

- One append-only `responses.jsonl` per output directory. Each row stores: key, case id, raw response, token counts, status.
- **Key:** sha256 of canonical JSON of `{request_schema_version, provider, base_url, model, text, question}`. The key is a fingerprint, not an encryption. Case text is not stored, but a short or public text can be guessed by dictionary attack, so the cache is treated as sensitive and is gitignored.
- **Semantics:** the first success row for a key is authoritative. Error rows are ignored once a success exists. Failed keys are retried on the next run. A rerun skips successes.
- Duplicate texts that are in flight at the same time are sent once.
- A cache hit for a moving model id (`jev-latest`) prints a staleness warning.
- G1 verifies the raw response does not echo `state` (U6). If it does, the cache stores only the answer fields.

### 4.5 Safety rules in code

- Key from the env var only. A test sets a fake key and greps every output file, log line and exception for it.
- Errors report status and the API error type or code only. No raw response bodies and no case text ever go into logs or exceptions.
- Retries: 429, 529, other 5xx, connection resets and timeouts, with exponential backoff plus jitter, honouring `Retry-After` if present, at most 5 attempts. Other 4xx are not retried. A timeout retry can be billed twice, so it is logged.
- **Spend cap:** the runner reserves the estimated cost of a request at dispatch and settles to actual cost on return, so concurrency cannot overshoot. Actual spend is appended to the ledger.
- `estimate` counts tokens as characters divided by 4 plus per-request overhead measured at G1, with no network.
- Before the first network call in a directory the CLI prints that case text will be sent to the provider and requires `--yes`, or an interactive yes when stdin is a terminal.
- Reports never print case text by default. An optional `--show-worst N` prints the most confident wrong cases, for the owner's label audit.

### 4.6 CLI and exit codes

```
estimate --config c.toml --data cases.csv
run      --config c.toml --data cases.csv --out out/ [--limit N] [--yes]
report   --scores out/scores.csv [--costs 15:1] [--out out/] [--show-worst N]
```

`--costs` is written `miss:false_alarm`, so `15:1` means a miss costs 15 and a false alarm costs 1.

Exit codes: 0 success, including a report that carries warnings or has no test split (it then states "no cost claim"); 2 bad input or config;
3 insufficient data, no recommendation produced; 4 the run ended with some cases unscored after retries (the run is resumable); 5 spend cap reached; 130 interrupted.

`scores.csv` columns: `id,split,label,p,status`.

## 5. Statistics specification

All methods are fixed here so numbers are reproducible and cannot drift while we look at results.

**Conventions.** Positive class is "true". Predict positive when `p >= t`. Costs are integers, so costs are compared exactly.
Randomness is Python's `random.Random(seed)`, seeded per analysis. Percentiles use the type-7 linear definition
(`h = (n-1)q`, interpolate between the neighbouring order statistics). Bootstrap B = 2000.
Bins are `[i/10, (i+1)/10)` with the last bin closed, index `min(int(p*10), 9)`.
Wilson intervals use z = 1.959964.
Each analysis seeds its own generator as `random.Random(f"{seed}:{analysis_name}")`, so results do not depend on the order analyses run in.
Diagrams, ECE and the noise floor are computed on the test split (on the calibration split when there is no test split).
Predict-none is stored in JSON as `null` with `"predict_none": true`; it sorts above every finite candidate, and a percentile that lands on it is reported as "predict none".

1. **Reliability views.** Two diagrams of the same data:
   a. equal-width, 10 bins;
   b. equal-mass, 10 quantile bins: sort by `p` then `id`; the first `n mod 10` groups get `ceil(n/10)` rows and the rest get `floor(n/10)`; tied `p` values may span groups and are split by `id`. This view can show the region near a low threshold such as 0.0625.
   Each bin shows n, mean predicted p, observed positive rate, and a Wilson 95% interval. Bins with n < 5 are greyed and flagged. Empty bins are skipped.
   The cost-implied threshold and the data-based threshold are drawn on both.
2. **ECE with a noise floor.** ECE = sum over non-empty bins of (n_b / N) x |mean p_b minus observed rate_b|, reported for each view.
   Noise floor: 500 draws where each label is redrawn as `y_i ~ Bernoulli(p_i)` with the same `p` values and the same bin edges; take the 95th percentile ECE.
   The report says: "ECE x. A perfectly calibrated model at this sample size would show up to y." This is a one-sided 5% consistency check, not a proof of calibration.
   The miscalibration flag rule is: observed equal-width ECE above that 95th percentile. We do not report a bootstrap interval for ECE (it is biased at small n).
3. **Brier** score, and the Brier score of always predicting the calibration base rate. When scoring the test set, the calibration base rate is used.
4. **Threshold analysis (noul).**
   - cost(t) = `miss` x FN(t) + `false_alarm` x FP(t) on the calibration split.
   - Candidates: midpoints between consecutive distinct sorted probabilities, 0, and `+infinity` (predict none).
   - Take the minimum cost. Ties: sort tied candidates ascending and take the lower median (index floor((m-1)/2)); this is always a candidate and always optimal.
   - **Cost-implied threshold** `t_c = false_alarm / (false_alarm + miss)`, derived from costs alone.
   - **Bootstrap range** of the cost-minimising threshold: resample the calibration split B times, recompute the argmin, report the 2.5 and 97.5 percentiles.
     It is labelled "bootstrap range (descriptive, not a confidence interval)", because an argmin over a step cost is not a standard bootstrap target.
   - **Near-optimal band:** SE is the sample standard deviation of `cost_b(t*_b)`, the minimum cost on each bootstrap resample. The band is all candidates with `cost(t) <= cost(t*) + SE`, reported as the lowest and highest (any gaps are noted).
   - `t_c` is "inside the band" if `cost(t_c) <= cost(t*) + SE`, evaluated directly on the calibration split (`t_c` need not be a candidate). If so, the report says the costs alone are a good threshold on this data.
5. **Held-out evaluation (the only numbers used in the finding).** On the test split, the cost per 1,000 cases at: the data-based threshold, `t_c`, and 0.5, plus FN, FP, precision and recall for each.
   - **Primary contrast:** data-based threshold versus `t_c`. This measures what miscalibration costs at the decision point.
   - **Reference contrast:** each versus 0.5. This is expected to look good at a 15:1 ratio, so it is never the headline.
   - **Intervals (nested bootstrap):** for b = 1 to 2000: resample the calibration split with replacement (unstratified) and pick `t_b` by the tie rule; resample the test split with replacement;
     record (cost per 1,000 at `t_b`) minus (cost per 1,000 at `t_c`) on that same test resample. Report the 2.5 and 97.5 percentiles as the "bootstrap range". The point estimate uses the original data-based threshold.
6. **Failures.** The report lists failed cases by label. Held-out cost is shown two ways: failed cases excluded, and failed cases treated as predicted negative
   (the worst case for misses). If failures exceed 1% of cases or differ between classes, both numbers appear in the headline.
7. **Minimum data rules** (constants, documented in `docs/methods.md`):
   - Fewer than 30 positives or fewer than 30 negatives in the calibration split: exit 3, no recommendation, and a message that handles zero positives (the base rate is then unestimable).
   - Fewer than 100 positives: produce results with a loud "wide uncertainty" warning.
   - No test split: print the diagrams and ECE only, exit 0, and say "no cost claim without held-out data". An in-sample cost is never labelled as an evaluation.
8. **Cost-ratio sweep.** The report always includes an offline table for 1:1, 5:1, 15:1 and 50:1: `t_c`, data-based threshold, band, and held-out cost for each.
9. **What the tool cannot tell you** (printed in every report and in `docs/methods.md`): whether your labels are right; whether future traffic matches your history
   (a threshold chosen under one base rate does not transfer to a very different one); whether results hold after a model version change (the model string is recorded);
   calibration under a different question wording; anything about cases unlike your sample.

### Choice questions (stretch S2, design only)
Top label is the argmax of `probabilities` (ties broken by option order in the config; probabilities are renormalised if they sum to between 0.99 and 1.01, otherwise the case is an error;
the vendor `confidence` is recorded and disagreements are counted). Outcome is whether it equals the true label. Same bins, ECE and noise floor.
One-vs-rest for a `target` option reuses the noul analysis on `probabilities[target]`. The scores file then needs a `target` and `top_label` column.

## 6. Demo study (the finding)

### 6.1 Data
- **BANKING77** (PolyAI), CC BY 4.0 per the dataset card: 10,003 train, 3,080 test, 77 intents. Its test set has exactly 40 rows per intent (3,080 / 77),
  so the test base rate is k/77 for k positive intents. That base rate is an artefact of the dataset and is stated as such.
- `scripts/fetch_banking77.py` downloads from the canonical source and verifies a sha256 recorded in `NOTICE`. M0 confirms the URL and re-reads the license text.
- **Question:** "Is the customer reporting a charge, withdrawal or card use they did not make or authorise?" (noul).
- **Grouping:** the exact list of positive intents and the reason for each is written in `demo/analysis-plan.md` from label names alone, before the first count and before any Jev call.
  Required: k >= 4, so that m = 30 gives at least 120 calibration positives and the test set has 40k >= 160 positives.
- **Fallback, declared now:** if fewer than 4 intents are defensible, switch to CLINC150 out-of-scope versus in-scope (CC BY 3.0), decided from the label list before any Jev call.
- **M0 checks, recorded in `NOTICE`:** per-intent counts in train and in test. m = 30 needs every intent to have at least 30 train rows, plus enough positive-intent train rows outside the calibration sample for 50 dev positives.
  The test set is expected to have exactly 40 rows per intent. If any of this fails, stop and tell the owner rather than adjusting m.
- Why this task: it matches the `reports_unauthorized` judgment in TypeSafe's "Don't Call It a Decision Model" post, and the cost asymmetry is natural.

### 6.2 Splits and discipline (the Silenz rules applied)
- **Calibration set:** from train, `m` rows per intent chosen by one seeded permutation (m = 30, fixed, never raised), so the calibration prior matches the test prior exactly (k/77).
- **Dev set:** 50 positive and 50 negative rows from train rows outside the calibration sample. Used only to confirm the API shape and fix the wording.
  A wording revision is made only for visible errors, refusals or misreadings in the response text, never to improve dev calibration or cost, at most 2 revisions. Dev results are logged in `RUN.md` and excluded from every reported number.
- **Test set:** all 3,080 official test rows, scored once.
- **Order of operations (this is what freezes the analysis):**
  1. Before any Jev call: commit `demo/grouping.md` (positive intents and a reason for each, k, m), run `make_demo_split.py`, and commit `splits.csv` with its sha256. These use labels only.
  2. Run G1 on dev rows. Then commit `demo/analysis-plan.md` with the final wording, the seed, costs, headline ratio and why, the section 5 statistics, and "we publish whatever results".
  3. Run the calibration set (G2a). Compute and commit the data-based thresholds for all four ratios (1:1, 5:1, 15:1, 50:1) and the hash of `scores.csv`.
  4. Only then score the test set (G2b). The G2b request quotes the frozen thresholds and the hash, and the owner's written yes quotes them back, because local commits alone can be amended.
- Report exact-duplicate texts between calibration and test (count, and a sensitivity row with them removed).
- Any change to the analysis after step 1 is logged as a deviation in `demo/RUN.md`. Nothing is changed silently.
- The pinned model is `jev-1.14.0`. `demo/RUN.md` records the returned model string, date, commit, config hash, request counts, failures, cost, and the cumulative spend.

### 6.3 Reporting rules for the finding
- Headline, one sentence, held-out numbers with bootstrap ranges: "On N held-out cases, the data-based threshold t (bootstrap range a to b) changed expected cost per 1,000 cases from X (at the cost-implied threshold t_c) to Y (range), and from Z at 0.5."
- "About the same cost" is defined in advance: the nested bootstrap range of the primary difference includes 0. If so, the finding says: "Jev's yes-probabilities were usable as probabilities here, so set the threshold from your costs." That is a real and useful result.
- Always-stated caveats: BANKING77 is public and may have been in training; the binary grouping is ours; labels were written for intent detection; the test base rate is an artefact of the dataset;
  one dataset, one question, one model version, one date; failures and how they were handled; 15:1 is illustrative.
- After the run the owner may look at the 20 most confident wrong cases. They are reported separately as label-quality evidence and never change a label in the headline. Showing the texts is allowed under CC BY 4.0 with attribution.
- Never "Jev is (or is not) calibrated". Only "on this task and sample".
- The README prior-work paragraph cites the published Jev calibration papers only after the owner or Claude has re-read the primary source, makes no claim of being first,
  and states the delta in one sentence: same question, your own data, a threshold from your own costs, with intervals and a noise floor.

## 7. Milestones and calendar

Calendar facts: 2026-12-01 is a Tuesday; the application went in that day. Four to five business days later is Monday 12-07 or Tuesday 12-08.
Saturday 12-05 and Sunday 12-06 are not working days unless the owner opts in.
**Critical path:** provider, then G1, then analysis plan, then calibration run, then frozen threshold, then test run, then finding, then README, then G3, then send.
The riskiest unknowns (U1 to U6) sit at G1, so the provider is built first and stats are built while waiting on gates.

### Wed 12-02: M0 and the provider
- D1 settled by the owner. `git init`, `LICENSE`, `NOTICE`, `.gitignore` (`.env`, `out/`, `.cache/`, caches, `*.key`), `pyproject.toml`, empty package, a CI workflow file (not pushed), `BACKLOG.md`.
- Confirm the BANKING77 URL, license text and sha256. Re-read TypeSafe's "Don't Call It a Decision Model" post for naming.
- `config.py`, `data.py`, `cache.py`, `providers/jev.py`, `runner.py`, `cli.py` (`estimate`, `run`), with tests against a local mock HTTP server: success, 429 then success, 5xx, 401, malformed body, a boolean in place of a number, timeout, interrupted then resumed, spend cap with concurrency, key never in outputs.
- Exit: `estimate` works offline, mock tests pass, no remote configured.

### Thu 12-03: G1, stats, analysis plan, calibration run
- **Before G1 (labels only, no Jev):** commit `demo/grouping.md`, run `make_demo_split.py`, commit `splits.csv` and its sha256 (section 6.2, step 1).
- **G1 (needs the owner's yes):** up to 300 dev calls (for at most 2 wording revisions of 100 rows each, plus the first pass) and the U2 repeat check (5 cases x 20 = 100 calls). Settles U1 to U6 and is written into section 3. If U1 fails, stop and tell the owner.
  After G1, commit `demo/analysis-plan.md` with the final wording.
- While waiting for G1: `stats.py`, `svg.py`, `report.py` with tests: Wilson against hand-computed values; a simulated perfectly calibrated model (ECE below the noise floor, `t_c` inside the band); a simulated overconfident model (flag raised); ties, all-positive, all-negative, tiny n, zero positives, missing test split, failed-case handling, same seed gives byte-identical `report.json` (which contains no timestamps; run metadata is in `run.json`).
- **G2a (owner's yes, with the estimate shown first):** run the calibration set. Compute and commit the thresholds for all four ratios and the `scores.csv` hash.

### Fri 12-04: test run, finding, examples, README draft
- **G2b (owner's yes, quoting the frozen thresholds and the hash):** score the test set once. The owner agrees to answer within a set window on Friday morning; without that answer Thursday and Friday do not fit one developer's calendar. Produce `report.md`, `report.json`, `run.json`, `scores.csv`, `RUN.md`.
- Write `demo/FINDING.md` (one paragraph plus a table) with every number produced by the code from `scores.csv`.
- Build `examples/sample.csv` (BANKING77 train rows only, never test, with a `split` column and at least 40 positives per split, attribution in `NOTICE`) and `examples/unauthorized.toml`. `run` on it must finish in under 3 minutes at concurrency 8. Its live run needs gate G2c.
- Draft the README with the finding and diagram first, then the quick start (including `read -s TYPESAFE_API_KEY && export TYPESAFE_API_KEY` and `--yes`), input format, how to read the report, how to choose costs, what it cannot tell you, prior work, license and data attribution.
- **Cutoff:** if the test run is not done by the end of Friday, Monday morning finishes it before any other task. If it is still not done by Monday noon, the email carries a clearly labelled "run in progress" note and no unrecorded number. It never goes with a number we cannot reproduce.

### Mon 12-07: finish, verify, publish (with approval)
- `docs/claims.md` and `docs/methods.md` complete. Em dash check. Secret scan over the full git history, `out/` and `demo/results/`.
- Fresh-venv test from the README on a clone, timed against the goal test. If it needs a live Jev call, that call needs gate G2c; otherwise it uses the offline `report` path.
- **G3 (owner's yes):** create `vickyonit/<name>`, push, make public. After the push, clone from GitHub into a fresh virtualenv and run one offline `report`.
- Owner deliverables: the repo link, `FINDING.md`, a draft email of 120 words or fewer (Claude drafts, the owner edits and sends), and an optional one-line memo edit pointing at the tool under Days 31 to 60.
- Owner sends the email Monday evening or Tuesday 12-08. Claude never sends it.

### After the definition of done (only if time remains before sending, never delaying it)
S1 static viewer, then S2, then S3.

## 8. Approval gates (nothing crosses these without a written yes)

| Gate | Action | Needed before |
|---|---|---|
| D1 | Choose the name | M0 `git init` |
| G1 | First live Jev call (at most 100 dev rows plus repeats) | the live smoke test |
| G2a | Calibration run, estimate shown first | the calibration run |
| G2b | Test run, quoting the frozen thresholds and `scores.csv` hash | scoring the test set |
| G2c | Any live run of `examples/` or other later live calls, with a stated maximum number of requests | each such run |
| G3 | Create the GitHub repo, push, make it public | any publication |
| G4 | Any post, email or message | never done by Claude |

The owner may approve G1 and G2a together up front. G2b is always separate because it is the one-shot held-out step.
Claude never sends the email, never pushes to a remote, never prints or reads the key, and never runs `env`, `printenv`, `set -x` or `echo $TYPESAFE_API_KEY`, or reads shell rc files.
Exceptions never render request headers. CI never receives a key.

**How live runs get the key without Claude seeing it:** the owner exports the key in the terminal that launches the session, or runs live commands personally (`! <command>` in this session).
Claude never asks for the key. Claude's own secret scan is pattern-based. The owner runs the exact-value scan and reports only the counts:
`git log -p --all | grep -cF "$TYPESAFE_API_KEY"`, and the same `grep -rcF` over `out/` and `demo/results/`. Every count must be 0.

## 9. Evidence and honesty

- `docs/claims.md`: every factual claim in the README and email, with a pointer to evidence (a file, a doc URL or a run id) and the date verified. A claim without evidence is deleted, not softened.
- Third-party numbers (papers) are cited only after the primary source is re-read. The 2026-12-02 research notes are summaries of truncated pages and are not citable as they stand.
- The README's "What this cannot tell you" section is written before the finding, and the finding must not delete from it.
- The mcp-schema-bridge bar: no claim without a recorded response, a probe or a citation, each dated.

## 10. Risks and responses

| Risk | Response |
|---|---|
| Real response differs from the docs | Stop at G1, tell the owner, adjust the plan. No guessing. |
| Responses are not deterministic | Report the spread neutrally in the limits; the finding is conditional on the cached draw. |
| Refusals or odd responses cluster on positive cases | Section 5.6: both treatments of failures in the headline. |
| Too few positives | Section 6.1 grouping rule and CLINC150 fallback, decided before any Jev call. |
| Result is unflattering to Jev | Publish it, framed as the method working. Pre-committed. |
| Result is a null (costs alone are good enough) | That is the finding. Pre-committed. |
| Rate limits stricter than expected | Lower concurrency; resume makes this cheap. |
| Scope creep | Section 2, `BACKLOG.md`, the goal test at each day's end. |
| Overclaiming | Section 6.3 rules and the claims ledger. |
| Public data seen in training | Disclosed as a caveat. |
| A user sends private data without realising | First-run notice and `--yes`, documented in the README. |
| Key leak | Env var only, `read -s` in docs, secret-scan test and full-history scan before G3, `.gitignore`. |
| Naming conflicts with TypeSafe's own framing | D1 before M0. |
| Time overrun | Stretch items are last and never delay the email; Friday cutoff and the labelled fallback. |

## 11. Review log

- **Pass 1 (independent reviewers, statistics and engineering; goal, scope and schedule).** Findings folded into this version:
  weekend counted as working days (fixed in section 7); missing `examples/` (added); goal test versus no `split` column (random split rule); headline compared against a strawman 0.5
  (primary contrast is now the cost-implied threshold); threshold "interval" was not a valid CI (renamed to a descriptive bootstrap range, added a near-optimal band, nested bootstrap);
  non-deterministic row order (sort by id); `--yes` missing from the quick start; equal-width bins hide the region near a low threshold (added equal-mass view); calibration/test prior mismatch (calibration matched to test per intent);
  dev set too small to tune wording (stratified 50/50); threshold not provably frozen before the test run (G2a/G2b split); tie and predict-none edge cases; retries, error-body leaks, spend race and ledger;
  cache semantics; failure bias; scope cuts (playground, choice, JS port moved to stretch); Peach-data rule; key hygiene; naming conflict (D1); prior-art acknowledgement; deliverables and G3 on the calendar.
- **Pass 2:** the v2 rewrite.
- **Pass 3 (fresh reviewer, contradictions and underspecification).** Verified sound: weekdays, `t_c = 1/16`, the lower-median tie rule, 4 x 30 = 120 positives.
  Fixed in v3: freeze order (grouping and splits are committed before any Jev call); the k rules (k >= 4 or CLINC150, m fixed at 30, per-intent counts checked at M0); impossible key-scan wording (owner runs the exact-value scan);
  near-optimal band definition; ECE, noise floor, seed derivation and nested bootstrap steps; predict-none as `null`; all four ratio thresholds frozen before the test run and quoted in the G2b request;
  "about the same" defined before results; dev wording revisions bounded and G1 sized to match; gate G2c for `examples/` live runs; equal-mass group sizes; Wilson z; `--costs` order; em dash scan scope; Friday cutoff versus Monday send.
- **Remaining before coding:** the owner settles D1 (name) and pre-approves G1 and G2a. These are decisions, not plan defects.
