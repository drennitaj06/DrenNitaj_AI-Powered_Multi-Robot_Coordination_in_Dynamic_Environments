"""Maze preprocessing (prepare, manifest reproducibility, selection) and the E1-maze executor."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from robocoord.cli import main as cli_main
from robocoord.data import manifest, prepare
from robocoord.experiments.planning_runs import MAZE_FAMILY, family_index, run_query
from robocoord.experiments.spec import ExperimentSpec, PlannerSetting

FIX = Path(__file__).resolve().parents[2] / "fixtures" / "data" / "mazes"


def _raw(tmp_path: Path) -> Path:
    raw = tmp_path / "raw" / "mazes"
    shutil.copytree(FIX, raw)
    (raw / "dataset-metadata.json").write_text(
        json.dumps({"info": {"licenses": [{"name": "CC0-1.0"}]}}), "utf-8"
    )
    (raw / "perfect_maze" / "maze9_dim3.txt").write_text("1 1 1\n", "utf-8")  # malformed
    return raw


def test_prepare_converts_reports_failures_and_is_reproducible(tmp_path: Path) -> None:
    raw, proc, man = _raw(tmp_path), tmp_path / "proc", tmp_path / "manifests" / "mazes.json"
    stats = prepare.prepare_mazes(raw, proc, man)
    assert stats["files_found"] == 3 and stats["converted"] == 2 and stats["failed"] == 1
    assert stats["by_kind"] == {"imperfect": 1, "perfect": 1}
    assert stats["disconnected"] == 1 and stats["side_max"] == 5
    m = json.loads(man.read_text("utf-8"))
    assert m["licence"]["kaggle_metadata_label"] == [{"name": "CC0-1.0"}]
    assert m["licence"]["review"].startswith("pending")  # a label is not a review
    assert manifest.reproducible(m, raw, proc) == []
    first = manifest.hash_tree(proc)
    shutil.rmtree(proc)
    prepare.prepare_mazes(raw, proc, None)
    assert manifest.hash_tree(proc) == first  # same raw files → identical processed files


def test_selection_is_seeded_and_reports_shortfall(tmp_path: Path) -> None:
    raw, proc = _raw(tmp_path), tmp_path / "proc"
    prepare.prepare_mazes(raw, proc, None)
    sel = prepare.select_mazes(proc, [2], per_dim=2)
    assert sel["maps_by_side"]["5"] == [
        "maps/perfect/maze0_dim2.map",
        "maps/imperfect/maze7_dim2.map",
    ]
    assert prepare.select_mazes(proc, [2], per_dim=2) == sel
    assert prepare.select_mazes(proc, [2, 9], per_dim=4)["shortfall"] == {"2": 2, "9": 4}


def test_dropped_dataset_refuses(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="dropped"):
        prepare.main(["prepare", "olist", "--raw", str(tmp_path)])


def test_cli_data_prepare_and_gate(tmp_path: Path) -> None:
    raw = _raw(tmp_path)
    args = ["data", "prepare", "mazes", "--raw", str(raw.parent),
            "--processed", str(tmp_path / "p"), "--manifests", str(tmp_path / "m")]  # fmt: skip
    assert cli_main(args) == 0
    assert (tmp_path / "m" / "mazes.json").is_file()
    assert cli_main(["data", "gate", "--raw", str(raw.parent), "--out", str(tmp_path / "g")]) == 0
    assert (tmp_path / "g" / "gate.md").is_file()


def test_e1_maze_query_runs_and_keeps_synthetic_keys(tmp_path: Path) -> None:
    raw, proc = _raw(tmp_path), tmp_path / "proc"
    prepare.prepare_mazes(raw, proc, None)
    prepare.select_mazes(proc, [2], per_dim=2)
    spec = ExperimentSpec(
        name="t", kind="planner_queries", seed_base=33_000,
        fixed={"maze_selection": str(proc / "selection.json")},
        planners={"astar": PlannerSetting("astar", "astar")},
    )  # fmt: skip
    outcome, m = run_query(spec, {"family": MAZE_FAMILY, "size": 5, "map": 0, "pair": 0,
                                  "planner": "astar"})  # fmt: skip
    assert outcome == "ok"
    assert m["free_cells"] == 9
    assert family_index("open") == 0 and family_index(MAZE_FAMILY) == 100
    with pytest.raises(ValueError):
        run_query(spec, {"family": MAZE_FAMILY, "size": 5, "map": 5, "pair": 0, "planner": "astar"})
