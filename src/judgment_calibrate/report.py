"""Turn scored rows into report.json, report.md and SVG diagrams. See PLAN.md section 5."""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

from . import stats as S
from .errors import InsufficientData
from .svg import C_IMPLIED, C_STAR, cost_curve_svg, reliability_svg

RATIOS = ((1, 1), (5, 1), (15, 1), (50, 1))
MIN_CLASS = 30
WIDE_UNCERTAINTY = 100


def th(t):
    """Threshold for JSON: finite float, or null with predict_none."""
    if t is None or not math.isfinite(t):
        return {"t": None, "predict_none": True}
    return {"t": t, "predict_none": False}


def fmt_t(t) -> str:
    if t is None or (isinstance(t, float) and not math.isfinite(t)):
        return "predict none"
    return f"{t:.4g}"


def _rng(seed, name):
    return random.Random(f"{seed}:{name}")


def _view(groups, ps, ys, seed, name, draws):
    bins = S.summarize_groups(groups, ps, ys)
    e = S.ece(groups, ps, ys)
    nf = S.noise_floor(groups, ps, _rng(seed, f"noise:{name}"), draws)
    return {"bins": bins, "ece": e, "noise_floor": nf, "above_noise_floor": e > nf["p95"]}


def _eval_at(ps, ys, t, miss, fa, failed_pos, n_failed):
    c = S.confusion(ps, ys, t)
    cost = S.cost_at(ps, ys, t, miss, fa)
    n = len(ps)
    out = {"threshold": th(t), **c, "cost": cost, "n": n,
           "cost_per_1000_failed_excluded": cost * 1000.0 / n}
    n_all = n + n_failed
    out["cost_per_1000_failed_as_negative"] = (cost + miss * failed_pos) * 1000.0 / n_all
    return out


def analyze(rows: list[dict], miss: int, fa: int, seed: int, boot: int = 2000, noise_draws: int = 500) -> dict:
    cal = [r for r in rows if r["split"] == "calibrate" and r["status"] == "ok"]
    te = [r for r in rows if r["split"] == "test" and r["status"] == "ok"]
    cal_fail = [r for r in rows if r["split"] == "calibrate" and r["status"] != "ok"]
    te_fail = [r for r in rows if r["split"] == "test" and r["status"] != "ok"]

    cal_pos = sum(r["label"] for r in cal)
    cal_neg = len(cal) - cal_pos
    if cal_pos < MIN_CLASS or cal_neg < MIN_CLASS:
        if cal_pos == 0:
            need = "the calibration split has no positive cases, so the base rate cannot be estimated"
        else:
            rate = cal_pos / len(cal)
            need = (f"at the observed base rate of {rate:.1%} you need about {math.ceil(MIN_CLASS / rate)} "
                    f"calibration cases for {MIN_CLASS} positives" if cal_pos < MIN_CLASS else
                    f"the calibration split has only {cal_neg} negatives")
        raise InsufficientData(
            f"Not enough data to recommend a threshold: calibration split has {cal_pos} positives and "
            f"{cal_neg} negatives, and the minimum is {MIN_CLASS} of each ({need}).")

    warnings = []
    if cal_pos < WIDE_UNCERTAINTY:
        warnings.append(f"Only {cal_pos} positives in the calibration split (under {WIDE_UNCERTAINTY}). "
                        "Treat the threshold and its range as very uncertain.")
    if not te:
        warnings.append("No test split, so no cost claim is made. Held-out data is needed to evaluate a threshold.")
    n_failed_all = len(cal_fail) + len(te_fail)
    if n_failed_all:
        warnings.append(f"{n_failed_all} cases failed to score and are excluded from the diagrams, ECE and thresholds.")

    cal_ps = [r["p"] for r in cal]
    cal_ys = [r["label"] for r in cal]
    ev = te if te else cal
    ev_ps = [r["p"] for r in ev]
    ev_ys = [r["label"] for r in ev]
    ev_ids = [r["id"] for r in ev]

    ratios = sorted(set(RATIOS) | {(miss, fa)})
    views = {
        "equal_width": _view(S.width_groups(ev_ps), ev_ps, ev_ys, seed, "width", noise_draws),
        "equal_mass": _view(S.mass_groups(ev_ps, ev_ids), ev_ps, ev_ys, seed, "mass", noise_draws),
    }
    base_rate = cal_pos / len(cal)
    brier = {"model": S.brier(ev_ps, ev_ys), "base_rate_only": S.brier_constant(base_rate, ev_ys),
             "base_rate_used": base_rate, "evaluated_on": "test" if te else "calibrate"}

    sweeps = {}
    held = {}
    thresholds = {}
    for m, f in ratios:
        key = f"{m}:{f}"
        ana = S.threshold_analysis(cal_ps, cal_ys, m, f, _rng(seed, f"thr:{key}"), boot)
        thresholds[key] = {
            "miss": m, "false_alarm": f,
            "data_based": th(ana["threshold"]),
            "cost_implied": ana["cost_implied_threshold"],
            "bootstrap_range": [th(ana["bootstrap_range"][0]), th(ana["bootstrap_range"][1])],
            "near_optimal_band": [th(ana["band"][0]), th(ana["band"][1])],
            "cost_implied_inside_band": ana["cost_implied_inside_band"],
            "calibration_cost_at_data_based": ana["min_cost"],
            "calibration_cost_at_cost_implied": ana["cost_at_cost_implied"],
            "bootstrap_se_of_min_cost": ana["bootstrap_se_of_min_cost"],
            "bootstrap_draws": ana["bootstrap_draws"],
        }
        sweeps[key] = S.Grouped(cal_ps, cal_ys).sweep(m, f)
        if te:
            fpos = sum(r["label"] for r in te_fail)
            held[key] = {
                "data_based": _eval_at([r["p"] for r in te], [r["label"] for r in te], ana["threshold"], m, f, fpos, len(te_fail)),
                "cost_implied": _eval_at([r["p"] for r in te], [r["label"] for r in te], ana["cost_implied_threshold"], m, f, fpos, len(te_fail)),
                "half": _eval_at([r["p"] for r in te], [r["label"] for r in te], 0.5, m, f, fpos, len(te_fail)),
            }
    headline_key = f"{miss}:{fa}"
    nested = None
    if te:
        nested = S.nested_contrast(cal_ps, cal_ys, [r["p"] for r in te], [r["label"] for r in te],
                                   miss, fa, _rng(seed, f"nested:{headline_key}"), boot)
    failures = {
        "calibrate": {"total": len(cal_fail), "positives": sum(r["label"] for r in cal_fail)},
        "test": {"total": len(te_fail), "positives": sum(r["label"] for r in te_fail)},
        "reasons": sorted({r["status"] for r in cal_fail + te_fail}),
    }
    if te and te_fail:
        rate_f = len(te_fail) / (len(te) + len(te_fail))
        if rate_f > 0.01:
            warnings.append(f"{rate_f:.1%} of test cases failed (over 1%). Both failure treatments are shown in the held-out table.")

    return {
        "costs": {"miss": miss, "false_alarm": fa, "headline": headline_key},
        "counts": {"calibrate": {"scored": len(cal), "positives": cal_pos, "negatives": cal_neg},
                   "test": {"scored": len(te), "positives": sum(r["label"] for r in te),
                            "negatives": len(te) - sum(r["label"] for r in te)} if te else None},
        "failures": failures,
        "warnings": warnings,
        "reliability_evaluated_on": "test" if te else "calibrate",
        "reliability": views,
        "brier": brier,
        "thresholds": thresholds,
        "held_out": held or None,
        "nested_contrast_headline": nested,
        "_sweeps": sweeps,   # stripped before writing
        "_cal_n": len(cal),
    }


def _clean(o):
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items() if not k.startswith("_")}
    if isinstance(o, list):
        return [_clean(v) for v in o]
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return o


def _t(x):  # threshold dict -> text
    return "predict none" if x["predict_none"] else f"{x['t']:.4g}"


LIMITS = """## What this cannot tell you

- Whether your labels are right. Calibration is measured against the labels you supplied.
- Whether future traffic will look like this history. A threshold chosen under one base rate does not transfer to a very different one.
- Whether results hold after a model version change. Rerun when the model changes (the model string is recorded in `run.json`).
- Anything about calibration under a different question wording.
- Anything about cases unlike your sample.
- The bootstrap ranges are descriptive. A threshold chosen by minimising a step-shaped cost is not a standard bootstrap target, so they are not 95% confidence intervals.
"""


def render_markdown(res: dict, show_worst: list[dict] | None = None) -> str:
    c = res["costs"]
    hk = c["headline"]
    t = res["thresholds"][hk]
    L = []
    L.append("# Calibration report\n")
    L.append(f"Costs: a missed positive costs **{c['miss']}**, a false alarm costs **{c['false_alarm']}** (`{hk}`).\n")
    for w in res["warnings"]:
        L.append(f"> **Warning:** {w}\n")
    cc = res["counts"]
    L.append("## Data\n")
    L.append(f"- Calibration split: {cc['calibrate']['scored']} scored, {cc['calibrate']['positives']} positive, {cc['calibrate']['negatives']} negative.")
    if cc["test"]:
        L.append(f"- Test split: {cc['test']['scored']} scored, {cc['test']['positives']} positive, {cc['test']['negatives']} negative.")
    else:
        L.append("- Test split: none.")
    f = res["failures"]
    L.append(f"- Failed to score: {f['calibrate']['total']} calibration, {f['test']['total']} test "
             f"({f['test']['positives']} of the failed test cases are positive).\n")

    L.append("## Threshold\n")
    L.append(f"- Threshold implied by your costs alone: **{t['cost_implied']:.4g}** (`false_alarm / (false_alarm + miss)`). "
             "This is the best threshold if the probabilities are perfectly calibrated.")
    L.append(f"- Data-based threshold: **{_t(t['data_based'])}**, chosen on the calibration split.")
    L.append(f"- Bootstrap range of that threshold (descriptive, not a confidence interval): {_t(t['bootstrap_range'][0])} to {_t(t['bootstrap_range'][1])}.")
    L.append(f"- Near-optimal band (calibration cost within one bootstrap standard error of the minimum): {_t(t['near_optimal_band'][0])} to {_t(t['near_optimal_band'][1])}.")
    if t["cost_implied_inside_band"]:
        L.append("- The cost-implied threshold is inside the band: **on this data, your costs alone give a good threshold.**\n")
    else:
        L.append("- The cost-implied threshold is **outside** the band: the probabilities are not behaving like calibrated probabilities at the decision point, and the data-based threshold is likely better.\n")
    L.append("![Cost curve](cost_curve.svg)\n")

    if res["held_out"]:
        h = res["held_out"][hk]
        n = h["data_based"]["n"]
        L.append(f"## Held-out result ({n} test cases)\n")
        L.append("Cost per 1,000 cases. Lower is better. The first number excludes failed cases; the second counts failed cases as predicted negative (the worst case for misses).\n")
        L.append("| Threshold | Value | FN | FP | Precision | Recall | Cost / 1,000 (excl. failed) | Cost / 1,000 (failed as negative) |")
        L.append("|---|---|---|---|---|---|---|---|")
        for name, label in (("data_based", "Data-based"), ("cost_implied", "Cost-implied"), ("half", "0.5 (reference)")):
            e = h[name]
            pr = "n/a" if e["precision"] is None else f"{e['precision']:.3f}"
            rc = "n/a" if e["recall"] is None else f"{e['recall']:.3f}"
            L.append(f"| {label} | {_t(e['threshold'])} | {e['fn']} | {e['fp']} | {pr} | {rc} | "
                     f"{e['cost_per_1000_failed_excluded']:.1f} | {e['cost_per_1000_failed_as_negative']:.1f} |")
        nc = res["nested_contrast_headline"]
        lo, hi = nc["vs_cost_implied_per_1000"]
        lo2, hi2 = nc["vs_half_per_1000"]
        d = h["data_based"]["cost_per_1000_failed_excluded"] - h["cost_implied"]["cost_per_1000_failed_excluded"]
        L.append("")
        L.append(f"**Primary contrast:** data-based minus cost-implied is **{d:+.1f}** cost per 1,000 cases "
                 f"(bootstrap range {lo:+.1f} to {hi:+.1f}, re-choosing the threshold on every draw).")
        if nc["includes_zero_vs_cost_implied"]:
            L.append("The range includes 0, so on this data the two thresholds cost about the same.")
        d2 = h["data_based"]["cost_per_1000_failed_excluded"] - h["half"]["cost_per_1000_failed_excluded"]
        L.append(f"Reference: data-based minus 0.5 is {d2:+.1f} (range {lo2:+.1f} to {hi2:+.1f}). "
                 "This reference is expected to look good at a high miss cost and is not the headline.\n")
    else:
        L.append("## Held-out result\n\nNo test split, so no cost claim is made.\n")

    L.append("## Cost-ratio sweep\n")
    L.append("| miss:false alarm | Cost-implied | Data-based | Band | Held-out cost/1,000 at data-based | at cost-implied |")
    L.append("|---|---|---|---|---|---|")
    for key in sorted(res["thresholds"], key=lambda k: int(k.split(":")[0]) / int(k.split(":")[1])):
        tk = res["thresholds"][key]
        ho = res["held_out"][key] if res["held_out"] else None
        a = f"{ho['data_based']['cost_per_1000_failed_excluded']:.1f}" if ho else "n/a"
        b = f"{ho['cost_implied']['cost_per_1000_failed_excluded']:.1f}" if ho else "n/a"
        L.append(f"| {key} | {tk['cost_implied']:.4g} | {_t(tk['data_based'])} | {_t(tk['near_optimal_band'][0])} to {_t(tk['near_optimal_band'][1])} | {a} | {b} |")
    L.append("")

    ev = res["reliability_evaluated_on"]
    L.append(f"## Reliability (computed on the {ev} split)\n")
    for name, title, img in (("equal_width", "Equal-width bins", "reliability_equal_width.svg"),
                             ("equal_mass", "Equal-mass bins (10 groups of equal size)", "reliability_equal_mass.svg")):
        v = res["reliability"][name]
        nf = v["noise_floor"]
        L.append(f"### {title}\n")
        L.append(f"ECE **{v['ece']:.4f}**. A perfectly calibrated model at this sample size would show up to **{nf['p95']:.4f}** "
                 f"(95th percentile of {nf['draws']} simulations). "
                 + ("ECE is **above** that level, which is evidence of miscalibration." if v["above_noise_floor"]
                    else "ECE is within that level, so there is no evidence of miscalibration at this sample size (this does not prove calibration)."))
        L.append(f"\n![{title}]({img})\n")
        L.append("| Bin | n | Positives | Mean predicted | Observed rate | 95% Wilson | |")
        L.append("|---|---|---|---|---|---|---|")
        for b in v["bins"]:
            flag = "too few to read" if b["too_few"] else ""
            L.append(f"| {b['bin']} | {b['n']} | {b['positives']} | {b['mean_p']:.4f} | {b['rate']:.4f} | "
                     f"{b['wilson_lo']:.4f} to {b['wilson_hi']:.4f} | {flag} |")
        L.append("")
    br = res["brier"]
    L.append(f"Brier score {br['model']:.5f} (always predicting the calibration base rate {br['base_rate_used']:.4f} gives {br['base_rate_only']:.5f}). Lower is better.\n")

    if show_worst:
        L.append("## Most confident wrong cases (for your own label check)\n")
        L.append("| id | label | p | text |\n|---|---|---|---|")
        for w in show_worst:
            txt = w["text"].replace("|", "\\|").replace("\n", " ")
            L.append(f"| {w['id']} | {w['label']} | {w['p']:.4f} | {txt} |")
        L.append("")
    L.append(LIMITS)
    return "\n".join(L)


def worst_cases(rows: list[dict], texts: dict[str, str], n: int) -> list[dict]:
    ok = [r for r in rows if r["status"] == "ok" and r["split"] == ("test" if any(x["split"] == "test" and x["status"] == "ok" for x in rows) else "calibrate")]
    wrong = sorted(ok, key=lambda r: (-abs(r["p"] - r["label"]), r["id"]))
    out = []
    for r in wrong:
        if (r["p"] >= 0.5) != bool(r["label"]):
            out.append({"id": r["id"], "label": bool(r["label"]), "p": r["p"], "text": texts.get(r["id"], "")})
        if len(out) >= n:
            break
    return out


def build_report(rows: list[dict], out_dir: Path, miss: int, fa: int, seed: int,
                 boot: int = 2000, noise_draws: int = 500, texts: dict[str, str] | None = None,
                 show_worst: int = 0) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    res = analyze(rows, miss, fa, seed, boot, noise_draws)
    hk = res["costs"]["headline"]
    t = res["thresholds"][hk]
    t_star = t["data_based"]["t"] if not t["data_based"]["predict_none"] else math.inf
    band = (t["near_optimal_band"][0]["t"], t["near_optimal_band"][1]["t"])
    band = (band[0] if band[0] is not None else math.inf, band[1] if band[1] is not None else math.inf)
    for name, title, key in (("reliability_equal_width.svg", "Reliability, equal-width bins", "equal_width"),
                             ("reliability_equal_mass.svg", "Reliability, equal-mass bins", "equal_mass")):
        v = res["reliability"][key]
        n_ev = sum(b["n"] for b in v["bins"])
        markers = [("data-based threshold", t_star, C_STAR), ("cost-implied threshold", t["cost_implied"], C_IMPLIED)]
        (out_dir / name).write_text(reliability_svg(v["bins"], title, markers, zoom=(key == "equal_mass"), n_total=n_ev), encoding="utf-8")
    (out_dir / "cost_curve.svg").write_text(
        cost_curve_svg(res["_sweeps"][hk], res["_cal_n"], t_star, t["cost_implied"], band,
                       f"Calibration cost by threshold ({hk})"), encoding="utf-8")
    worst = worst_cases(rows, texts or {}, show_worst) if show_worst and texts else None
    (out_dir / "report.md").write_text(render_markdown(res, worst), encoding="utf-8")
    (out_dir / "report.json").write_text(
        json.dumps(_clean(res), indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    return res
