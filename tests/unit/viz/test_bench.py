"""NFR-PERF-2 benchmark plumbing (Issue #8): the approved matrix, the step-time statistics and a
tiny end-to-end run. The real measurements are made outside the test suite."""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path

import pytest

from robocoord.viz import bench

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[3]


def test_matrix_is_the_approved_one() -> None:
    req, full = bench.matrix("required"), bench.matrix("full")
    assert len(req) == 20 and len(set(req)) == 20
    assert len(full) == 37 and len(set(full)) == 37
    groups = Counter(c.group for c in full)
    assert groups == {"required": 20, "rsd": 12, "shield": 5}
    assert all(c.controller in bench.LEARNED for c in full if c.supervisor)
    assert all((c.planner, c.allocator) == ("astar", "auction") for c in full if c.shield)
    with pytest.raises(ValueError):
        bench.matrix("other")


def test_stats_of_known_step_times() -> None:
    s = bench.stats([0.05, 0.05, 0.2, 0.1])
    assert s["steps"] == 4 and s["total_s"] == pytest.approx(0.4)
    assert s["rate"] == pytest.approx(10.0)
    assert s["median_ms"] == pytest.approx(75.0) and s["max_ms"] == pytest.approx(200.0)
    assert s["over_100ms"] == 1
    assert bench.stats([]) == {"steps": 0}


def test_tiny_benchmark_run_writes_records_env_and_summary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("pygame")
    monkeypatch.chdir(ROOT)
    out = tmp_path / "bench"
    args = ["--out", str(out), "--demos", "occupied-goal", "--matrix", "required",
            "--max-steps", "2"]  # fmt: skip
    assert bench.main(args) == 0
    recs = [json.loads(x) for x in (out / "records.jsonl").read_text("utf-8").splitlines()]
    assert len(recs) == 20
    for r in recs:
        if r["controller"] in bench.LEARNED:
            assert r["status"] in ("ok", "skipped")  # skipped only without local checkpoints
        else:
            assert r["status"] == "ok" and r["steps"] == 2 and r["rate"] > 0
        if r["status"] == "skipped":
            assert r["reason"]
    assert json.loads((out / "env.json").read_text("utf-8"))["pygame_ce"]
    assert "NFR-PERF-2" in (out / "summary.md").read_text("utf-8")
    assert bench.main(args) == 0  # resumable: nothing is run again
    assert len((out / "records.jsonl").read_text("utf-8").splitlines()) == 20
