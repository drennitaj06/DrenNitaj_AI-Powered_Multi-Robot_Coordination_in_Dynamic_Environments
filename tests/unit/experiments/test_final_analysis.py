"""E5 analysis statistics (seed-level unit, flow-time lower bound, caveats); synthetic data."""

from __future__ import annotations

import numpy as np
import pytest

from robocoord.experiments import final_analysis as fa
from robocoord.experiments.stats import paired_bootstrap


def test_cluster_bootstrap_equals_paired_bootstrap_with_one_pair_per_seed() -> None:
    rng = np.random.default_rng(1)
    x, y = rng.normal(1, 1, 50).tolist(), rng.normal(0, 1, 50).tolist()
    d = [a - b for a, b in zip(x, y, strict=True)]
    cl = fa.cluster_bootstrap(d, list(range(50)))
    ep = paired_bootstrap(x, y)
    assert cl.n == 50 and cl.value == pytest.approx(ep.value)
    assert (cl.low, cl.high) == pytest.approx((ep.low, ep.high))


def test_cluster_bootstrap_does_not_shrink_with_replicated_pairs() -> None:
    """Six identical pairs per seed carry no extra information: the seed-level CI must not
    narrow, while the episode-pair CI does (the pseudo-replication the audit found)."""
    rng = np.random.default_rng(2)
    d1 = rng.normal(0.5, 1, 50).tolist()
    seeds1 = list(range(50))
    d6, seeds6 = d1 * 6, seeds1 * 6
    one, six = fa.cluster_bootstrap(d1, seeds1), fa.cluster_bootstrap(d6, seeds6)
    assert six.n == 50 and six.value == pytest.approx(one.value)
    assert (six.high - six.low) == pytest.approx(one.high - one.low, rel=0.05)
    ep6 = paired_bootstrap(d6, [0.0] * len(d6))
    assert ep6.high - ep6.low < 0.6 * (six.high - six.low)


def test_seed_means() -> None:
    ids, m = fa.seed_means([1.0, 3.0, 10.0], [7, 7, 9])
    assert ids == [7, 9] and m.tolist() == [2.0, 10.0]


def test_algorithm_bootstrap_seeds_keeps_point_and_ignores_replication() -> None:
    rng = np.random.default_rng(3)
    x = rng.normal(1, 1, (3, 40))
    y = rng.normal(0, 1, (3, 40))
    seeds = list(range(40))
    one = fa.algorithm_bootstrap_seeds(x.tolist(), y.tolist(), seeds, n_boot=4000)
    rep = fa.algorithm_bootstrap_seeds(np.tile(x, 3).tolist(), np.tile(y, 3).tolist(),
                                       seeds * 3, n_boot=4000)  # fmt: skip
    assert one["mean"] == pytest.approx(float(x.mean() - y.mean()))
    assert rep["mean"] == pytest.approx(one["mean"])
    assert (rep["high"] - rep["low"]) == pytest.approx(one["high"] - one["low"], rel=0.1)


def test_flow_lower_bound_counts_undelivered_as_latest_released() -> None:
    # 4 scheduled tasks released at 0, 0, 10, 20; episode truncated at 100 with 2 delivered
    rec = {"released": 4, "delivered": 2, "steps": 100, "mean_flow_time": 30.0}
    lb = fa.flow_lower_bound(rec, [0, 0, 10, 20], until=0)
    assert lb == pytest.approx((2 * 30.0 + (100 - 10) + (100 - 20)) / 4)
    # complete episode: the bound is the delivered-only mean
    done = {"released": 4, "delivered": 4, "steps": 60, "mean_flow_time": 25.0}
    assert fa.flow_lower_bound(done, [0, 0, 10, 20], until=0) == pytest.approx(25.0)
    # online arrivals (2 beyond the scheduled ones) are placed at min(until, t_end - 1)
    arr = {"released": 3, "delivered": 1, "steps": 400, "mean_flow_time": 10.0}
    assert fa.flow_lower_bound(arr, [0], until=200) == pytest.approx((10.0 + 2 * 200) / 3)
    # no delivery: no delivered-only flow, but a bound exists
    none = {"released": 2, "delivered": 0, "steps": 50, "mean_flow_time": None}
    assert fa.flow_lower_bound(none, [0, 5], until=0) == pytest.approx((50 + 45) / 2)


def test_flow_caveat_only_for_delivered_only_flow_with_low_completion() -> None:
    assert fa._flow_caveat(fa.FLOW, 0.99, 0.97) == ""
    assert "not interpretable" in fa._flow_caveat(fa.FLOW, 0.63, 0.99)
    assert fa._flow_caveat("completion", 0.5, 0.99) == ""


def test_tested_rows_report_family_size_and_both_units() -> None:
    def rec(seed: int, alloc: str, comp: float) -> dict[str, object]:
        return {"planner": "astar", "allocator": alloc, "level": "static", "seed": seed,
                "completion": comp, "released": 10, "delivered": int(comp * 10)}  # fmt: skip

    idx = {
        "a": {fa.key(r): r for s in range(20) for al in ("auction", "sequential")
              for r in [rec(s, al, 1.0)]},
        "b": {fa.key(r): r for s in range(20) for al in ("auction", "sequential")
              for r in [rec(s, al, 0.5 + 0.02 * s)]},
    }  # fmt: skip
    rows = fa._tested_rows([{"a": "a", "b": "b", "keep": lambda k: True, "labels": {}}],
                           idx, ("completion",))  # fmt: skip
    (r,) = rows
    assert r["n_seeds"] == 20 and r["n_pairs"] == 40 and r["holm_m"] == 1
    assert r["p"] > r["p_ep"]  # 20 seed means vs 40 pseudo-independent pairs
    assert {"low_ep", "high_ep", "holm_p_ep", "caveat"} <= set(r)


def test_seed_bootstrap_exponent_recovers_slope_and_brackets_it() -> None:
    from robocoord.experiments.final_analysis_e6 import seed_bootstrap_exponent

    rng = np.random.default_rng(5)
    levels = {n: [{"seed": s, "steps": 100, "wall_s": 0.001 * n * 100 * rng.lognormal(0, 0.2)}
                  for s in range(20)] for n in (2, 4, 8, 16, 32)}  # fmt: skip
    lo, hi = seed_bootstrap_exponent(levels, n_boot=4000)
    jlo, jhi = seed_bootstrap_exponent(levels, joint=True, n_boot=4000)
    assert lo < 1.0 < hi and jlo < 1.0 < jhi
    assert hi - lo < 0.3
