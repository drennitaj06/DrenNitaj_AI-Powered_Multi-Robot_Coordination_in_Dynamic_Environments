"""A9 arrival rule: profile normalisation, exact cap analysis, capped and uncapped cases."""

from __future__ import annotations

from datetime import datetime

import numpy as np
import pytest

from robocoord.data import arrivals as arr


def test_hour_of_week_and_profile_normalisation() -> None:
    assert arr.hour_of_week(datetime(2016, 3, 7, 0, 30)) == 0  # a Monday
    assert arr.hour_of_week(datetime(2016, 3, 13, 23, 59)) == 167  # the Sunday after
    lam = arr.profile([0, 0, 1, 167])
    assert lam.mean() == pytest.approx(1.0)
    assert lam[0] == pytest.approx(2 * 168 / 4) and lam[5] == 0
    with pytest.raises(ValueError):
        arr.profile([])


def test_uncapped_profile_preserves_workload_and_shape() -> None:
    rng = np.random.default_rng(0)
    lam = arr.profile(rng.integers(0, 168, 50_000))  # mildly non-uniform, max λ̂ ≪ 20
    rep = arr.cap_report(lam)
    assert not rep.capped and rep.max_lambda < rep.cap_threshold == pytest.approx(20)
    assert rep.expected_uncapped == pytest.approx(0.05 * 201)  # 10.05
    assert rep.expected_bernoulli == pytest.approx(rep.expected_uncapped)
    assert rep.expected_poisson == pytest.approx(rep.expected_uncapped)
    assert rep.workload_ratio == pytest.approx(1.0) and rep.shape_tv_distance < 1e-12


def test_capped_profile_loses_workload_and_flattens_shape_but_poisson_does_not() -> None:
    hours = [10] * 40 + list(range(168))  # one extreme peak: λ̂(10) = 41·168/208 ≈ 33.1 > 20
    lam = arr.profile(hours)
    rep = arr.cap_report(lam)
    assert rep.capped and rep.capped_hours == (10,)
    assert rep.expected_bernoulli < rep.expected_uncapped  # the cap removes workload
    assert rep.workload_ratio < 0.99 and rep.shape_tv_distance > 0.01
    assert rep.expected_poisson == pytest.approx(rep.expected_uncapped)  # no cap needed


def test_sampled_rules_match_their_exact_expectations() -> None:
    lam = arr.profile([10] * 40 + list(range(168)))
    rep = arr.cap_report(lam)
    rng = np.random.default_rng(1)
    reps = 4_000
    for rule, target in (("bernoulli", rep.expected_bernoulli), ("poisson", rep.expected_poisson)):
        n = [
            len(arr.release_steps(rng, lam, int(rng.integers(168)), rule=rule)) for _ in range(reps)
        ]
        assert np.mean(n) == pytest.approx(target, rel=0.04)
    steps = arr.release_steps(np.random.default_rng(2), lam, 10, rule="poisson")
    assert steps == sorted(steps) and max(steps) <= 200
    with pytest.raises(ValueError):
        arr.release_steps(rng, lam, 0, rule="x")
