"""E7 (protocol Revision 4 §9): the maze family reproduces the synthetic generator exactly, the
900-task design, and scenario pairing / RNG isolation. Tests that need the local, git-ignored
data (maze maps, NYC population) or the training checkpoints are skipped when absent."""

from __future__ import annotations

import json
import random
import shutil
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from robocoord.experiments import e7
from robocoord.experiments import final_eval as fe
from robocoord.experiments.allocation_runs import _rng
from robocoord.experiments.final_tasks import V5_SELECTIONS
from robocoord.marl.evaluation import EvalTask
from robocoord.marl.scenarios import LEVELS
from robocoord.scenario.generators import random_density

ROOT = Path(__file__).resolve().parents[3]
DATA_FILES = (e7.MAZE_SELECTION, e7.MAZE_MANIFEST, e7.NYC_MANIFEST,
              e7.NYC_PROCESSED / "population.npy")  # fmt: skip
HAVE_DATA = all((ROOT / p).is_file() for p in DATA_FILES)
HAVE_CKPT = (ROOT / V5_SELECTIONS).is_file()
needs_data = pytest.mark.skipif(not HAVE_DATA, reason="local E7 data not present")
needs_ckpt = pytest.mark.skipif(not HAVE_CKPT, reason="local checkpoints not present")


def test_maze_generator_is_the_synthetic_generator_with_another_map() -> None:
    """With the synthetic random-density map, ``maze_scenario`` reproduces ``LEVELS["full"]``
    byte for byte: same parameters, same streams, same validation (§9)."""
    for sigma in (0, 1, 99, 20_300, 20_349):
        grid = random_density(32, 32, 0.15, _rng(sigma, 1))
        ours = e7.maze_scenario(sigma, grid, "x")
        ref = replace(LEVELS["full"].sample(sigma), name="x")
        assert fe.spec_sha256(ours) == fe.spec_sha256(ref)


@needs_ckpt
def test_design_has_exactly_900_combinations(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)
    tasks = e7.e7_tasks()
    check = e7.validate_manifest(tasks)
    assert check["ok"] and check["expected"] == check["actual"] == 900
    assert check["planners"] == ["astar"] and check["allocators"] == ["auction"]
    assert {t.seed for t in tasks} == set(fe.TEST_BLOCKS["E7"]) and check["blocks"] == ["E7"]
    rsd = [t for t in tasks if t.supervisor != "off"]
    assert len(rsd) == 300 and all(t.deadlock is True for t in rsd)
    assert {t.label for t in tasks if t.checkpoint} == {"madql-hist-s2", "mappo-v5-s3"}
    # the check reports what is wrong
    broken = e7.validate_manifest([*tasks[1:], tasks[5]])
    assert not broken["ok"] and len(broken["missing"]) == 1 and broken["duplicates"]
    stray = replace(tasks[0], seed=20_299)
    assert e7.validate_manifest([*tasks, stray])["unexpected"] == [("e7-synthetic", "reference",
                                                                    20_299)]  # fmt: skip


def test_arm_of_distinguishes_off_and_rsd() -> None:
    off = EvalTask("madql", "e7-maze", 1, checkpoint="c", label="madql-hist-s2")
    rsd = replace(off, supervisor="R+S", deadlock=True)
    assert e7.arm_of(off) == "madql-s2-off" and e7.arm_of(rsd) == "madql-s2-rsd"
    with pytest.raises(ValueError):
        e7.arm_of(EvalTask("ppo", "e7-maze", 1, label="ippo-v5-s3"))


@needs_data
def test_families_are_reproducible_and_isolated(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)
    a, b = e7.e7_sources(), e7.e7_sources()
    assert a[e7.SYNTHETIC] is LEVELS["full"]
    for fam in e7.FAMILIES:
        first = fe.spec_sha256(a[fam].sample(10_020))
        # unrelated RNG use in between: other seeds, global numpy / random state
        for s in (10_021, 7, 10_025):
            a[fam].sample(s)
        np.random.seed(123)
        np.random.random(1000)
        random.random()
        assert fe.spec_sha256(a[fam].sample(10_020)) == first  # same family + seed → same
        assert fe.spec_sha256(b[fam].sample(10_020)) == first  # independent instance → same
        assert fe.spec_sha256(a[fam].sample(10_021)) != first


@needs_data
def test_maze_family_uses_only_the_e7_pool(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)
    maze = e7.MazeFamily.load()
    sel = json.loads((ROOT / e7.MAZE_SELECTION).read_text("utf-8"))
    assert list(maze.pool) == sel["e7_pool"] and len(maze.pool) == 10
    assert all((g.width, g.height) == (43, 43) for g in maze.grids)
    used = {maze.maze_index(s) for s in fe.TEST_BLOCKS["E7"]}
    assert used <= set(range(10))
    spec = maze.sample(20_300)
    assert spec.grid.to_rows() == maze.grids[maze.maze_index(20_300)].to_rows()
    assert len(spec.obstacles) == 8 and len(spec.tasks) == 16 and len(spec.map_events) == 12
    assert spec.arrivals.kind == "bernoulli" and spec.max_steps == 400


@needs_data
def test_maze_family_refuses_a_changed_pool(tmp_path: Path) -> None:
    for rel in (e7.MAZE_SELECTION, e7.MAZE_MANIFEST, e7.FIDELITY_TOML):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, tmp_path / rel)
    sel = json.loads((ROOT / e7.MAZE_SELECTION).read_text("utf-8"))
    for m in sel["e7_pool"]:
        (tmp_path / e7.MAZE_SELECTION.parent / m).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / e7.MAZE_SELECTION.parent / m, tmp_path / e7.MAZE_SELECTION.parent / m)
    e7.MazeFamily.load(tmp_path)  # intact copy loads
    victim = tmp_path / e7.MAZE_SELECTION.parent / sel["e7_pool"][0]
    victim.write_text(victim.read_text("utf-8") + "\n", "utf-8")
    with pytest.raises(e7.MazeIntegrityError, match="differs from the manifest"):
        e7.MazeFamily.load(tmp_path)


@needs_data
@needs_ckpt
def test_all_arms_of_one_instance_record_the_same_scenario(monkeypatch: pytest.MonkeyPatch) -> None:
    """Two arms (rule-based, quick) on each family and a validation seed: identical
    ``instance_sha256``, equal to a fresh regeneration; the scenario source is unchanged after
    the episodes (no RNG or state leaks from execution into generation)."""
    monkeypatch.chdir(ROOT)
    sources = e7.e7_sources()
    before = {f: fe.spec_sha256(sources[f].sample(10_020)) for f in e7.FAMILIES}
    tasks = [t for t in e7.e7_tasks(seeds=[10_020], block="B")
             if e7.arm_of(t) in {"reference", "baseline"}]  # fmt: skip
    with fe.installed(sources):
        recs = [fe.run_one(t) for t in tasks]
    assert all(r["status"] == "ok" for r in recs), [r.get("detail") for r in recs]
    for f in e7.FAMILIES:
        assert {r["instance_sha256"] for r in recs if r["level"] == f} == {before[f]}
        assert fe.spec_sha256(sources[f].sample(10_020)) == before[f]
    assert fe.pairing_errors(recs) == []
