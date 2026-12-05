"""Final-evaluation task lists (counts = protocol §3), instance hashing and pairing."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from robocoord.experiments import final_eval as fe
from robocoord.experiments import final_tasks as ft
from robocoord.marl.scenarios import LEVELS

ROOT = Path(__file__).resolve().parents[3]
HAVE_CHECKPOINTS = (ROOT / ft.V5_SELECTIONS).is_file()
needs_ckpt = pytest.mark.skipif(not HAVE_CHECKPOINTS, reason="local checkpoints not present")


def test_spec_hash_is_deterministic_and_sensitive() -> None:
    a, b = LEVELS["full"].sample(20_500), LEVELS["full"].sample(20_500)
    assert fe.spec_sha256(a) == fe.spec_sha256(b)
    assert fe.spec_sha256(a) != fe.spec_sha256(LEVELS["full"].sample(20_501))
    t0 = a.tasks[0]
    moved = replace(a, tasks=(replace(t0, release=t0.release + 1), *a.tasks[1:]))
    assert fe.spec_sha256(moved) != fe.spec_sha256(a)  # release times are part of the identity


def test_pairing_errors() -> None:
    ok = [{"status": "ok", "level": "full", "seed": 1, "instance_sha256": "x"}] * 2
    assert fe.pairing_errors(ok) == []
    bad = [*ok, {"status": "ok", "level": "full", "seed": 1, "instance_sha256": "y"}]
    assert fe.pairing_errors(bad) == ["full/1: ['x', 'y']"]


def test_e6_cells_are_the_17_designed_cells() -> None:
    cells = ft.e6_cells()
    assert len(cells) == 17
    assert "e6:N8-T2-S32-D15" in cells and "e6:N32-T2-S64-D15" in cells
    for d in ft.e6_dists().values():
        assert d.dynamics == "obstacles" and d.obstacles == (ft.E6_OBSTACLES,)


@needs_ckpt
def test_e5_counts_match_protocol(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)
    arms = ft.e5_tasks()
    assert {k: len(v) for k, v in arms.items()} == {
        "off-rule": 1_200, "off-learned": 5_400, "rsd": 2_700, "shield": 450,
    }  # fmt: skip
    every = [t for v in arms.values() for t in v]
    assert len({fe.task_key(t) for t in every}) == 9_750  # no duplicate task
    assert {t.seed for t in every} == set(fe.TEST_BLOCKS["E5"])
    assert all(t.block == "E5" for t in every)
    assert {t.planner for t in arms["rsd"]} == {"astar"}  # A2: A* only
    assert all(t.supervisor == "R+S" and t.deadlock is True for t in arms["rsd"])
    assert {t.shield for t in arms["shield"]} == {"predictive"}
    assert Counter(t.label.split("-")[0] for t in arms["off-learned"]) == {
        "madql": 1_800, "mappo": 1_800, "ippo": 1_800,
    }  # fmt: skip
    for t in every:
        assert t.checkpoint is None or (ROOT / t.checkpoint).is_file()


@needs_ckpt
def test_e6_counts_and_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)
    tasks = ft.e6_tasks()
    assert len(tasks) == 1_760
    assert Counter(t.planner for t in tasks) == {"astar": 1_360, "rrtstar": 400}
    learned = [t for t in tasks if t.controller != "baseline"]
    assert all(t.supervisor == "R+S" and t.deadlock for t in learned)  # A4
    assert {t.label for t in learned} == {"madql-hist-s2", "mappo-v5-s3", "ippo-v5-s3"}
    assert {t.seed for t in tasks} == set(fe.TEST_BLOCKS["E6"])


def test_campaign_run_refuses_without_authorization(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="refused"):
        fe.main(["run", "E5", "--out", str(tmp_path)])
    assert not (tmp_path / "records.jsonl").exists()


def test_e6_cell_episode_records_instance_hash() -> None:
    dists = ft.e6_dists()
    small = {"e6:N2-T2-S32-D15": dists["e6:N2-T2-S32-D15"]}
    with fe.installed(small):
        # a validation seed: unit tests never execute a final-evaluation instance
        rec = fe.run_one(fe.EvalTask("baseline", "e6:N2-T2-S32-D15", 10_020, block="B"))
    assert rec["status"] == "ok" and rec["robots"] == 2
    assert rec["instance_sha256"] == fe.spec_sha256(dists["e6:N2-T2-S32-D15"].sample(10_020))


def test_e6_cells_fix_k8_composition_and_horizon() -> None:
    """E6 decision (2026-11-30): K = 8 (4 random walks + 4 patrols), T = 400, every cell."""
    for key, d in ft.e6_dists().items():
        spec = d.sample(0)  # training seed: generation check only
        models = Counter(o.model for o in spec.obstacles)
        assert models == {"random_walk": 4, "patrol": 4}, key
        assert spec.max_steps == 400 and spec.arrivals.kind == "none" and not spec.map_events
        c = ft.e6_cells()[key]
        assert len(spec.tasks) == c["robots"] * c["tasks_per_robot"]
        assert spec.grid.width == c["size"] and len(spec.robots) == c["robots"]


def test_e6_analysis_runs_on_runner_records(tmp_path: Path) -> None:
    from robocoord.experiments import final_analysis_e6 as a6

    dists = ft.e6_dists()
    cell = "e6:N2-T2-S32-D15"
    out = tmp_path / "r.jsonl"
    tasks = [fe.EvalTask("baseline", cell, 10_020, block="B", label="baseline"),
             fe.EvalTask("baseline", cell, 10_021, block="B", label="baseline")]  # fmt: skip
    fe.run(tasks, out, extra={cell: dists[cell]}, cap_s=600.0)
    # Without the official task list (it needs the git-ignored checkpoint selections) the
    # missing-task check is reported as not checked; the rest of the analysis is unchanged.
    res = a6.analyse(a6.load(out))
    assert res["integrity"]["missing_tasks"] == "not checked"
    assert res["integrity"]["records"] == 2 and res["integrity"]["pairing_errors"] == []
    row = next(r for r in res["outcomes"] if r["cell"] == cell)
    assert row["ok"] == 2 and row["completed"] + row["truncated"] == 2
    assert row["undelivered"] >= 0 and "arbitration time per step" in res["not_measured"]
    assert "Obstacle density" in a6.render(res)
