"""Maze manifest (protocol Revision 4): the frozen constants' hash, the selection under the
manifest, and the gate's plan / manifest checks. Synthetic fixtures only."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from robocoord.data import gate, manifest, prepare

FIX = Path(__file__).resolve().parents[2] / "fixtures" / "data" / "mazes"
FILES = ["imperfect_maze/maze7_dim2.txt", "perfect_maze/maze0_dim2.txt"]


def _plan() -> dict[str, object]:
    e1 = [{"kind": k, "requested_d": 2, "requested_side": 5, "actual_d": 2, "actual_side": 5,
           "substituted": False, "files": [f]}
          for k, f in (("perfect", FILES[1]), ("imperfect", FILES[0]))]  # fmt: skip
    e7 = {"kind": "imperfect", "requested_d": 2, "actual_d": 2, "substituted": False,
          "files": [FILES[0]]}  # fmt: skip
    return {"download_files": FILES, "e1": e1, "e7": e7, "rule": {"seed": 33_000},
            "substitutions": []}  # fmt: skip


def _repo(tmp_path: Path) -> Path:
    """A repository-shaped tree: data/raw/mazes, data/manifests, configs/data/fidelity.toml."""
    raw = tmp_path / "data" / "raw" / "mazes"
    shutil.copytree(FIX, raw)
    (raw / "dataset-metadata.json").write_text('{"info": {"licenses": [{"name": "CC0-1.0"}]}}')
    (tmp_path / "configs" / "data").mkdir(parents=True)
    (tmp_path / "configs" / "data" / "fidelity.toml").write_text("[mazes]\nselection_seed = 1\n")
    (tmp_path / "data" / "manifests").mkdir(parents=True)
    (tmp_path / "data" / "manifests" / "mazes_plan.json").write_text(json.dumps(_plan()))
    return tmp_path


def _prepare_and_select(repo: Path) -> tuple[Path, Path, Path]:
    raw, proc = repo / "data" / "raw" / "mazes", repo / "data" / "processed" / "mazes"
    man, plan = (
        repo / "data" / "manifests" / "mazes.json",
        repo / "data" / "manifests" / "mazes_plan.json",
    )
    toml = repo / "configs" / "data" / "fidelity.toml"
    prepare.prepare_mazes(raw, proc, man, toml)
    prepare.selection_from_plan(proc, json.loads(plan.read_text("utf-8")))
    prepare.record_selection(man, proc, plan, toml)
    return raw, proc, man


def test_prepare_records_the_frozen_toml_hash(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    raw, proc = repo / "data" / "raw" / "mazes", repo / "data" / "processed" / "mazes"
    man, toml = (
        repo / "data" / "manifests" / "mazes.json",
        repo / "configs" / "data" / "fidelity.toml",
    )
    prepare.prepare_mazes(raw, proc, man, toml)
    m = json.loads(man.read_text("utf-8"))
    assert m["fidelity_toml_sha256"] == manifest.sha256_file(toml)
    assert m["licence"]["review"].startswith("pending")  # still no human review


def test_selection_is_covered_by_the_manifest_without_a_cycle(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    raw, proc, man = _prepare_and_select(repo)
    m = json.loads(man.read_text("utf-8"))
    assert "selection.json" in m["processed_files"]
    assert m["selection"]["sha256"] == manifest.sha256_file(proc / "selection.json")
    assert m["selection"]["plan_sha256"] == manifest.sha256_file(
        repo / "data" / "manifests" / "mazes_plan.json"
    )
    assert manifest.reproducible(m, raw, proc) == []  # selection.json no longer reported
    assert not any(k.endswith("mazes.json") for k in m["processed_files"])  # no self-hash
    before = man.read_bytes()
    prepare.record_selection(man, proc, repo / "data" / "manifests" / "mazes_plan.json",
                             repo / "configs" / "data" / "fidelity.toml")  # fmt: skip
    assert man.read_bytes() == before  # idempotent


def test_record_selection_refuses_a_changed_map(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _, proc, man = _prepare_and_select(repo)
    m = next((proc / "maps").rglob("*.map"))
    m.write_text(m.read_text("utf-8") + "\n", "utf-8")
    with pytest.raises(SystemExit, match="differ from the manifest"):
        prepare.record_selection(man, proc, repo / "data" / "manifests" / "mazes_plan.json")


def test_cli_select_with_plan_updates_the_manifest(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    data = repo / "data"
    args = ["select-mazes", "--plan", str(data / "manifests" / "mazes_plan.json"),
            "--processed", str(data / "processed"), "--manifests", str(data / "manifests"),
            "--toml", str(repo / "configs" / "data" / "fidelity.toml")]  # fmt: skip
    prepare.prepare_mazes(data / "raw" / "mazes", data / "processed" / "mazes", None)
    with pytest.raises(SystemExit, match="run `data prepare mazes` first"):
        prepare.main(args)
    prepare.prepare_mazes(data / "raw" / "mazes", data / "processed" / "mazes",
                          data / "manifests" / "mazes.json",
                          repo / "configs" / "data" / "fidelity.toml")  # fmt: skip
    assert prepare.main(args) == 0
    assert "selection" in json.loads((data / "manifests" / "mazes.json").read_text("utf-8"))


def test_gate_reports_planned_files_and_manifest_state(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    raw, _proc, _man = _prepare_and_select(repo)
    report = gate.run_gate(repo / "data" / "raw", only=["K3"])
    reqs = {r["requirement"]: r["pass"] for r in report["datasets"]["K3"]["requirements"]}
    assert reqs["K3 every planned maze file present and valid"] is True
    assert reqs["K3 manifest reproduces the raw and processed files"] is True
    assert reqs["K3 manifest records the current fidelity.toml SHA-256"] is True
    assert reqs["K3 manifest records selection.json and the plan it came from"] is True
    # a freshly prepared manifest records no human review: the gate reads "pending" from it
    assert report["datasets"]["K3"]["licence_review"]["verdict"] == "pending"
    assert report["datasets"]["K3"]["status"].startswith("inspected; licence review pending (from ")
    (raw / FILES[1]).write_text("1 2\n", "utf-8")  # a planned raw file goes bad
    bad = gate.run_gate(repo / "data" / "raw", only=["K3"])
    reqs = {r["requirement"]: r["pass"] for r in bad["datasets"]["K3"]["requirements"]}
    assert reqs["K3 every planned maze file present and valid"] is False
    assert reqs["K3 manifest reproduces the raw and processed files"] is False
