"""Fidelity statistics (§7.4) and the snapping tie rule, on synthetic inputs."""

from __future__ import annotations

import numpy as np
import pytest

from robocoord.core.grid import OccupancyGrid
from robocoord.data import fidelity as fid
from robocoord.data import geo


def test_hour_of_day_distance() -> None:
    assert fid.hour_of_day_distance([0, 1, 2], [0, 1, 2]) == 0.0
    # all mass at 0 vs all at 23: the CDFs differ by 1 for k = 0..22
    assert fid.hour_of_day_distance([0] * 5, [23] * 5) == 1.0
    d = fid.hour_of_day_distance([0, 0, 1, 1], [0, 1, 1, 1])
    assert d == pytest.approx(0.25)
    with pytest.raises(ValueError):
        fid.hour_shares([])


def test_block_shares_pearson_and_ceiling() -> None:
    cells = np.array([[0, 0], [3, 3], [4, 0], [31, 31]])
    q = fid.block_shares(cells, 32, 32)
    assert q.size == 64 and q[0] == 0.5 and q[1] == 0.25 and q[63] == 0.25
    assert fid.pearson(q, q) == pytest.approx(1.0)
    assert np.isnan(fid.pearson(np.ones(4), q[:4]))
    rng = np.random.default_rng(0)
    hot = np.clip(rng.normal(8, 3, (20_000, 2)).round().astype(int), 0, 31)
    assert fid.split_half_ceiling(hot, 32, 32) > 0.99  # structured source: informative
    flat = rng.integers(0, 32, (2_000, 2))
    assert fid.split_half_ceiling(flat, 32, 32) < 0.95  # near-uniform source: noise-dominated
    with pytest.raises(ValueError):
        fid.block_shares(cells, 30, 32)


@pytest.mark.parametrize(
    ("r", "ceil", "expected"),
    [(0.95, 0.99, "pass"), (0.80, 0.99, "fail"), (0.99, 0.90, "inconclusive"),
     (0.99, float("nan"), "inconclusive"), (float("nan"), 0.99, "fail")],
)  # fmt: skip
def test_low_ceiling_is_never_a_pass(r: float, ceil: float, expected: str) -> None:
    assert fid.verdict_spatial(r, ceil, r_min=0.90, ceil_min=0.95) == expected


def test_terciles_tie_rule_and_share_difference() -> None:
    slack = [1.0, 1.0, 1.0, 2.0, 2.0, 3.0]
    t1, t2 = fid.terciles(slack)
    assert (t1, t2) == (pytest.approx(1.0 + 2 / 3 - 2 / 3), pytest.approx(2.0))
    lv = fid.priority_levels(slack, t1, t2)
    assert lv.tolist() == [3, 3, 3, 2, 2, 1]  # values on a boundary take the higher priority
    assert fid.level_shares(lv).tolist() == pytest.approx([1 / 6, 2 / 6, 3 / 6])
    assert fid.max_share_difference([1, 2, 3], [1, 2, 3]) == 0.0
    assert fid.max_share_difference([3, 3, 3], [1, 2, 3]) == pytest.approx(2 / 3)


def test_snap_random_tie_break_is_unbiased_deterministic_is_not() -> None:
    g = OccupancyGrid.from_rows([".....", ".....", "..@..", ".....", "....."])  # centre blocked
    det = {geo.snap(g, (2, 2))[0] for _ in range(10)}
    assert det == {(3, 2)}  # E first: always east
    rng = np.random.default_rng(0)
    draws = [geo.snap(g, (2, 2), rng)[0] for _ in range(4_000)]
    counts = {c: draws.count(c) for c in set(draws)}
    assert set(counts) == {(3, 2), (2, 3), (1, 2), (2, 1)}
    assert all(abs(v / 4_000 - 0.25) < 0.03 for v in counts.values())
    assert all(geo.snap(g, (2, 2), rng)[1] == 1 for _ in range(10))
