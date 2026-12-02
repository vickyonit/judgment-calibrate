import math
import random

from judgment_calibrate import stats as S


def sim(n, seed, transform=lambda p: p):
    """Model probabilities skewed low; true probability is transform(p)."""
    rng = random.Random(seed)
    ps, ys = [], []
    for _ in range(n):
        p = round(rng.random() ** 3, 4)
        ps.append(p)
        ys.append(1 if rng.random() < transform(p) else 0)
    return ps, ys


def test_wilson_known_values():
    lo, hi = S.wilson(5, 10)
    assert abs(lo - 0.2366) < 1e-3 and abs(hi - 0.7634) < 1e-3
    lo, hi = S.wilson(0, 10)
    assert lo == 0.0 and abs(hi - 0.2775) < 1e-3


def test_percentile_type7():
    assert S.percentile([1, 2, 3, 4], 0.5) == 2.5
    assert S.percentile([1, 2, 3, 4], 0.0) == 1
    assert S.percentile([1, 2, 3, 4], 1.0) == 4
    assert S.percentile([1.0, S.INF], 0.5) == S.INF
    assert S.percentile([S.INF, S.INF], 0.5) == S.INF


def test_bins_edges():
    g = S.width_groups([0.0, 0.0999, 0.1, 0.95, 1.0])
    assert g[0] == [0, 1] and g[1] == [2] and g[9] == [3, 4]


def test_mass_groups_sizes_and_ties():
    ps = [0.1] * 23
    ids = [f"{i:03d}" for i in range(23)]
    g = S.mass_groups(ps, ids)
    assert [len(x) for x in g] == [3, 3, 3, 2, 2, 2, 2, 2, 2, 2]
    assert sorted(i for grp in g for i in grp) == list(range(23))
    # ties are split by id, ascending
    assert g[0] == [0, 1, 2]


def test_sweep_and_tie_rule():
    ps = [0.1, 0.2, 0.8, 0.9]
    ys = [0, 1, 0, 1]
    g = S.Grouped(ps, ys)
    sweep = g.sweep(miss=15, fa=1)
    # candidates: 0, 0.15, 0.5, 0.85, inf
    assert [round(t, 2) for t, _ in sweep[:-1]] == [0.0, 0.15, 0.5, 0.85]
    assert sweep[-1][0] == S.INF
    costs = [c for _, c in sweep]
    # t=0: all positive, FP at 0.1 and 0.8 -> 2
    # t=0.15 (>=0.2): FP at 0.8 -> 1
    # t=0.5 (>=0.8): FN at 0.2 (15) + FP at 0.8 (1) -> 16
    # t=0.85 (>=0.9): FN at 0.2 -> 15
    # inf: FN at 0.2 and 0.9 -> 30
    assert costs == [2, 1, 16, 15, 30]
    t, c = S.pick_min(sweep)
    assert c == 1 and round(t, 2) == 0.15


def test_pick_min_lower_median_even_and_odd():
    assert S.pick_min([(0.0, 5), (0.1, 3), (0.2, 3), (0.3, 3), (0.4, 9)]) == (0.2, 3)
    assert S.pick_min([(0.0, 3), (0.1, 3), (0.2, 4), (0.3, 3)]) == (0.1, 3)


def test_cost_implied_threshold():
    assert S.cost_implied_threshold(15, 1) == 1 / 16
    assert S.cost_implied_threshold(1, 1) == 0.5


def test_all_one_class_and_ties():
    ps = [0.3] * 10
    g = S.Grouped(ps, [1] * 10)
    t, c = S.pick_min(g.sweep(15, 1))
    assert c == 0 and t == 0.0  # predict all positive
    g = S.Grouped(ps, [0] * 10)
    t, c = S.pick_min(g.sweep(15, 1))
    assert c == 0 and t == S.INF  # predict none


def test_adjacent_floats_threshold_still_splits():
    a = 0.5
    b = math.nextafter(a, 1.0)
    g = S.Grouped([a, b], [0, 1])
    t = g.threshold_at(1)
    assert a < t <= b


def test_calibrated_model_is_consistent_with_theory():
    ps, ys = sim(3000, seed=1)
    ana = S.threshold_analysis(ps, ys, 15, 1, random.Random("t:a"), boot=200)
    assert ana["cost_implied_inside_band"]
    groups = S.width_groups(ps)
    observed = S.ece(groups, ps, ys)
    floor = S.noise_floor(groups, ps, random.Random("t:nf"), draws=200)
    assert observed <= floor["p95"] * 1.25  # within noise (small slack for 200 draws)


def test_overconfident_model_is_flagged():
    # model says p, truth is p**2 (model overstates risk)
    ps, ys = sim(3000, seed=2, transform=lambda p: p ** 2)
    groups = S.width_groups(ps)
    observed = S.ece(groups, ps, ys)
    floor = S.noise_floor(groups, ps, random.Random("t:nf2"), draws=200)
    assert observed > floor["p95"]
    ana = S.threshold_analysis(ps, ys, 15, 1, random.Random("t:a2"), boot=200)
    assert ana["threshold"] > ana["cost_implied_threshold"]


def test_same_seed_same_result():
    ps, ys = sim(500, seed=3)
    a = S.threshold_analysis(ps, ys, 15, 1, random.Random("x"), boot=100)
    b = S.threshold_analysis(ps, ys, 15, 1, random.Random("x"), boot=100)
    assert a == b


def test_nested_contrast_runs_and_orders():
    cal_p, cal_y = sim(800, seed=4)
    te_p, te_y = sim(800, seed=5)
    r = S.nested_contrast(cal_p, cal_y, te_p, te_y, 15, 1, random.Random("n"), boot=100)
    lo, hi = r["vs_cost_implied_per_1000"]
    assert lo <= hi
    assert isinstance(r["includes_zero_vs_cost_implied"], bool)


def test_brier_and_constant():
    assert S.brier([0.0, 1.0], [0, 1]) == 0.0
    assert S.brier_constant(0.5, [0, 1]) == 0.25
