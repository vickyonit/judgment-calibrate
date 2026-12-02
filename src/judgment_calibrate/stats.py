"""Calibration statistics. Pure Python, no dependencies.

Every method here is specified in PLAN.md section 5. Costs are integers so
comparisons are exact. Predict positive when p >= t. Predict-none is t = inf.
"""
from __future__ import annotations

import math
import random
from typing import Sequence

Z95 = 1.959964
INF = math.inf


# ---------------------------------------------------------------- intervals

def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Wilson score interval for k successes in n trials."""
    if n <= 0:
        raise ValueError("wilson needs n > 0")
    ph = k / n
    z2 = z * z
    den = 1 + z2 / n
    centre = (ph + z2 / (2 * n)) / den
    half = z * math.sqrt(ph * (1 - ph) / n + z2 / (4 * n * n)) / den
    return max(0.0, centre - half), min(1.0, centre + half)


def percentile(sorted_vals: Sequence[float], q: float) -> float:
    """Type-7 (linear) percentile of an ascending list, q in [0, 1].

    A value of inf (predict none) is kept: if the position falls between a
    finite value and inf the answer is inf.
    """
    n = len(sorted_vals)
    if n == 0:
        raise ValueError("percentile of empty list")
    h = (n - 1) * q
    lo = math.floor(h)
    hi = math.ceil(h)
    a, b = sorted_vals[lo], sorted_vals[hi]
    if lo == hi or a == b:
        return a
    if math.isinf(b):
        return b
    return a + (h - lo) * (b - a)


def mean(xs: Sequence[float]) -> float:
    return sum(xs) / len(xs)


# ------------------------------------------------------------------- bins

def width_groups(ps: Sequence[float]) -> list[list[int]]:
    """10 equal-width bins [i/10, (i+1)/10), last bin closed. Returns index lists."""
    groups: list[list[int]] = [[] for _ in range(10)]
    for i, p in enumerate(ps):
        groups[min(int(p * 10), 9)].append(i)
    return groups


def mass_groups(ps: Sequence[float], ids: Sequence[str]) -> list[list[int]]:
    """10 equal-mass bins. Sort by (p, id); the first n mod 10 groups get one extra row."""
    n = len(ps)
    order = sorted(range(n), key=lambda i: (ps[i], ids[i]))
    base, extra = divmod(n, 10)
    groups: list[list[int]] = []
    pos = 0
    for g in range(10):
        size = base + 1 if g < extra else base
        groups.append(order[pos:pos + size])
        pos += size
    return groups


def summarize_groups(groups: list[list[int]], ps: Sequence[float], ys: Sequence[int]) -> list[dict]:
    """Per-bin n, mean predicted p, observed rate and Wilson interval. Empty bins are skipped."""
    out = []
    for g, idx in enumerate(groups):
        if not idx:
            continue
        n = len(idx)
        k = sum(ys[i] for i in idx)
        lo, hi = wilson(k, n)
        out.append({
            "bin": g,
            "n": n,
            "positives": k,
            "mean_p": mean([ps[i] for i in idx]),
            "rate": k / n,
            "wilson_lo": lo,
            "wilson_hi": hi,
            "too_few": n < 5,
        })
    return out


def ece(groups: list[list[int]], ps: Sequence[float], ys: Sequence[int]) -> float:
    """sum over non-empty bins of (n_b / N) * |mean p_b - rate_b|."""
    total = sum(len(g) for g in groups)
    if total == 0:
        raise ValueError("ece of no data")
    acc = 0.0
    for idx in groups:
        if not idx:
            continue
        mp = sum(ps[i] for i in idx) / len(idx)
        rt = sum(ys[i] for i in idx) / len(idx)
        acc += len(idx) / total * abs(mp - rt)
    return acc


def noise_floor(groups: list[list[int]], ps: Sequence[float], rng: random.Random,
                draws: int = 500) -> dict:
    """ECE we would see if the model were perfectly calibrated at this n.

    Labels are redrawn as Bernoulli(p_i) with the same p values and bins.
    """
    vals = []
    n = len(ps)
    for _ in range(draws):
        sim = [1 if rng.random() < ps[i] else 0 for i in range(n)]
        vals.append(ece(groups, ps, sim))
    vals.sort()
    return {"draws": draws, "median": percentile(vals, 0.5), "p95": percentile(vals, 0.95)}


def brier(ps: Sequence[float], ys: Sequence[int]) -> float:
    return sum((p - y) ** 2 for p, y in zip(ps, ys)) / len(ps)


def brier_constant(rate: float, ys: Sequence[int]) -> float:
    return sum((rate - y) ** 2 for y in ys) / len(ys)


# ------------------------------------------------------------- thresholds

class Grouped:
    """Rows grouped by distinct p value, so a cost sweep is O(distinct values)."""

    def __init__(self, ps: Sequence[float], ys: Sequence[int]):
        by: dict[float, tuple[list[int], list[int]]] = {}
        for i, (p, y) in enumerate(zip(ps, ys)):
            pos, neg = by.setdefault(p, ([], []))
            (pos if y else neg).append(i)
        self.vals = sorted(by)
        self.pos_idx = [by[v][0] for v in self.vals]
        self.neg_idx = [by[v][1] for v in self.vals]
        self.n = len(ps)

    def weights(self, counts: Sequence[int] | None) -> tuple[list[int], list[int]]:
        if counts is None:
            return ([len(x) for x in self.pos_idx], [len(x) for x in self.neg_idx])
        return ([sum(counts[i] for i in x) for x in self.pos_idx],
                [sum(counts[i] for i in x) for x in self.neg_idx])

    def threshold_at(self, i: int) -> float:
        """Candidate i: 0.0, midpoints between distinct values, then inf (predict none)."""
        d = len(self.vals)
        if i == 0:
            return 0.0
        if i >= d:
            return INF
        a, b = self.vals[i - 1], self.vals[i]
        t = (a + b) / 2
        if not (a < t <= b):  # adjacent floats: fall back to the upper value, p >= b still splits
            t = b
        return t

    def sweep(self, miss: int, fa: int, counts: Sequence[int] | None = None) -> list[tuple[float, int]]:
        """(threshold, cost) for every candidate, ascending threshold."""
        pos_w, neg_w = self.weights(counts)
        d = len(self.vals)
        fn = 0
        fp = sum(neg_w)
        out = []
        for i in range(d + 1):
            out.append((self.threshold_at(i), miss * fn + fa * fp))
            if i < d:
                fn += pos_w[i]
                fp -= neg_w[i]
        return out


def pick_min(sweep: list[tuple[float, int]]) -> tuple[float, int]:
    """Minimum cost; ties take the lower median of the tied thresholds (always a candidate)."""
    best = min(c for _, c in sweep)
    tied = [t for t, c in sweep if c == best]
    return tied[(len(tied) - 1) // 2], best


def cost_at(ps: Sequence[float], ys: Sequence[int], t: float, miss: int, fa: int,
            counts: Sequence[int] | None = None) -> int:
    cost = 0
    for i, (p, y) in enumerate(zip(ps, ys)):
        w = 1 if counts is None else counts[i]
        if not w:
            continue
        pred = p >= t
        if y and not pred:
            cost += miss * w
        elif (not y) and pred:
            cost += fa * w
    return cost


def confusion(ps: Sequence[float], ys: Sequence[int], t: float) -> dict:
    tp = fp = fn = tn = 0
    for p, y in zip(ps, ys):
        pred = p >= t
        if y and pred:
            tp += 1
        elif y:
            fn += 1
        elif pred:
            fp += 1
        else:
            tn += 1
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None}


def _resample_counts(n: int, rng: random.Random) -> list[int]:
    counts = [0] * n
    for i in rng.choices(range(n), k=n):
        counts[i] += 1
    return counts


def cost_implied_threshold(miss: int, fa: int) -> float:
    """Best threshold if the model were perfectly calibrated: fa / (fa + miss)."""
    return fa / (fa + miss)


def threshold_analysis(ps: Sequence[float], ys: Sequence[int], miss: int, fa: int,
                       rng: random.Random, boot: int = 2000) -> dict:
    """Data-based threshold, bootstrap range, near-optimal band, cost-implied threshold."""
    g = Grouped(ps, ys)
    sweep = g.sweep(miss, fa)
    t_star, c_star = pick_min(sweep)
    t_c = cost_implied_threshold(miss, fa)
    cost_tc = cost_at(ps, ys, t_c, miss, fa)

    ts: list[float] = []
    cs: list[int] = []
    for _ in range(boot):
        counts = _resample_counts(len(ps), rng)
        t_b, c_b = pick_min(g.sweep(miss, fa, counts))
        ts.append(t_b)
        cs.append(c_b)
    ts.sort()
    mu = sum(cs) / len(cs)
    se = math.sqrt(sum((c - mu) ** 2 for c in cs) / (len(cs) - 1)) if len(cs) > 1 else 0.0
    within = [t for t, c in sweep if c <= c_star + se]
    return {
        "threshold": t_star,
        "min_cost": c_star,
        "cost_implied_threshold": t_c,
        "cost_at_cost_implied": cost_tc,
        "bootstrap_range": [percentile(ts, 0.025), percentile(ts, 0.975)],
        "bootstrap_se_of_min_cost": se,
        "band": [min(within), max(within)],
        "cost_implied_inside_band": cost_tc <= c_star + se,
        "n_candidates": len(sweep),
        "bootstrap_draws": boot,
    }


def nested_contrast(cal_ps: Sequence[float], cal_ys: Sequence[int],
                    te_ps: Sequence[float], te_ys: Sequence[int],
                    miss: int, fa: int, rng: random.Random, boot: int = 2000) -> dict:
    """Held-out cost difference with the threshold re-chosen on every resample.

    For each draw: resample calibration, pick t_b; resample test; record cost per
    1,000 at t_b minus cost per 1,000 at the cost-implied threshold (primary) and
    at 0.5 (reference), on that same test resample.
    """
    g = Grouped(cal_ps, cal_ys)
    t_c = cost_implied_threshold(miss, fa)
    n_te = len(te_ps)
    prim: list[float] = []
    ref: list[float] = []
    for _ in range(boot):
        t_b, _ = pick_min(g.sweep(miss, fa, _resample_counts(len(cal_ps), rng)))
        counts = _resample_counts(n_te, rng)
        scale = 1000.0 / n_te
        c_b = cost_at(te_ps, te_ys, t_b, miss, fa, counts)
        prim.append((c_b - cost_at(te_ps, te_ys, t_c, miss, fa, counts)) * scale)
        ref.append((c_b - cost_at(te_ps, te_ys, 0.5, miss, fa, counts)) * scale)
    prim.sort()
    ref.sort()
    return {
        "draws": boot,
        "vs_cost_implied_per_1000": [percentile(prim, 0.025), percentile(prim, 0.975)],
        "vs_half_per_1000": [percentile(ref, 0.025), percentile(ref, 0.975)],
        "includes_zero_vs_cost_implied": percentile(prim, 0.025) <= 0 <= percentile(prim, 0.975),
    }
