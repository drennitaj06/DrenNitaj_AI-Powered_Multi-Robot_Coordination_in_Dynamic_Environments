"""AC-8 complexity harness (``tools/complexity/bench.py``): the analysis rules and a tiny engine
run. The measurements themselves are evidence, not tests; these tests check that the harness
fits what it claims to fit, refuses fits it should refuse, and times every in-engine component."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "complexity"))

import bench  # noqa: E402


def test_fit_recovers_an_exact_power_law() -> None:
    sizes = [10.0, 100.0, 1000.0, 10000.0]
    f = bench.fit(sizes, [3e-6 * s**1.5 for s in sizes])
    assert f["exponent"] == pytest.approx(1.5, abs=1e-9)
    assert f["r2"] == pytest.approx(1.0)
    assert f["ci_low"] == pytest.approx(1.5, abs=1e-6) and f["ci_high"] == pytest.approx(
        1.5, abs=1e-6
    )


def _rows(series: str, sizes: list[float], seconds: list[float]) -> list[dict[str, object]]:
    return [
        {"series": series, "size": s, "seconds": t} for s, t in zip(sizes, seconds, strict=True)
    ]


def test_fits_are_refused_for_too_few_sizes_short_ranges_and_timer_level_medians() -> None:
    rows = (
        _rows("bfs_field", [10, 100, 1000], [1e-3, 1e-2, 1e-1])  # 3 sizes
        + _rows("shield", [10, 20, 40, 80], [1e-3, 2e-3, 4e-3, 8e-3])  # 0.9 decades
        + _rows("supervisor", [1, 10, 100, 1000], [1e-7, 1e-5, 1e-4, 1e-3])  # timer level
        + _rows("segment_cost", [1, 10, 100, 1000], [1e-5, 1e-4, 1e-3, 1e-2])  # fit
    )
    a = bench.analyse(rows, overhead=1e-7)
    assert a["bfs_field"]["fit"] is None and "3 sizes" in a["bfs_field"]["no_fit_reason"]
    assert a["shield"]["fit"] is None and "decades" in a["shield"]["no_fit_reason"]
    assert a["supervisor"]["fit"] is None and "timer" in a["supervisor"]["no_fit_reason"]
    assert a["segment_cost"]["fit"]["exponent"] == pytest.approx(1.0)
    assert a["segment_cost"]["bound"] == "O(l + 1)"


def test_round_robin_times_every_size_and_every_case() -> None:
    rec = bench.Recorder()
    calls = {1.0: [lambda: None, lambda: None], 2.0: [lambda: None]}
    bench.round_robin(rec, "x", calls, min_time=0.0, seed=1)
    got = {(r["size"], r["case"]) for r in rec.rows}
    assert got == {(1.0, 0), (1.0, 1), (2.0, 0)}


def test_engine_runs_time_every_component() -> None:
    rec = bench.Recorder()
    base = bench._run_baseline(rec, 30500, 16, 2, 6)
    sup = bench._run_supervised(rec, 30500, 16, 2, 6, "n")
    assert base["physical"] == 0 and sup["physical"] == 0
    series = {r["series"] for r in rec.rows}
    assert series == {
        "baseline_controller",
        "shield",
        "path_monitor",
        "deadlock_resolver",
        "endpoint_recovery",
        "reference_follower",
        "supervisor",
        "observation_build",
    }
    # every timed value is non-negative; for the path monitor this also checks that its planner
    # queries (timed inside the monitor's own time) are subtracted, never over-subtracted
    assert all(r["seconds"] >= -1e-9 for r in rec.rows)
