"""Data-driven TOML scenarios (Issue #7): ``[data] family = "maze" | "nyc-taxi"``.

The first group needs no dataset (CI-safe): section exclusivity, unknown families and keys, the
held-out test-seed guard on the *effective* seed, and the distinction between genuinely missing
local data (:class:`DataUnavailableError`) and every other failure (plain ``ScenarioError``).
The second group uses the local, git-ignored processed data and is skipped only when that data
is absent: each file reproduces the E7 family's own instance and runs through the CLI.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from robocoord.experiments import e7
from robocoord.experiments.final_eval import TEST_BLOCKS, spec_sha256
from robocoord.scenario import ScenarioError, build_scenario, load_scenario
from robocoord.scenario.loader import DataUnavailableError

ROOT = Path(__file__).resolve().parents[3]
FILES = {"maze": ROOT / "configs/scenarios/data_maze.toml",
         "nyc-taxi": ROOT / "configs/scenarios/data_nyc.toml"}  # fmt: skip
HAVE_MAZE = (ROOT / e7.MAZE_SELECTION).is_file()
HAVE_NYC = (ROOT / e7.NYC_PROCESSED / "population.npy").is_file()


def _data(family: str = "maze", root: Path = ROOT, seed: int = 10_020, **extra: object) -> dict:
    return {"scenario": {"name": "t", "seed": seed}, "data": {"family": family, "root": str(root)},
            **extra}  # fmt: skip


# ------------------------------------------------------------------ CI-safe
@pytest.mark.parametrize("extra", [{"map": {"rows": ["..."]}}, {"arrivals": {"kind": "none"}},
                                   {"placement": {"robots": 1}}, {"tasks": []}])  # fmt: skip
def test_data_section_is_exclusive_with_hand_written_sections(extra: dict) -> None:
    with pytest.raises(ScenarioError, match="a data family fixes") as exc:
        build_scenario(_data(**extra))
    assert not isinstance(exc.value, DataUnavailableError)


def test_family_fixed_scenario_keys_are_rejected() -> None:
    d = _data()
    d["scenario"]["max_steps"] = 50
    with pytest.raises(ScenarioError, match=r"scenario\.max_steps"):
        build_scenario(d)


def test_unknown_family_and_unknown_key_are_errors() -> None:
    with pytest.raises(ScenarioError, match="unknown family"):
        build_scenario(_data(family="olist"))
    d = _data()
    d["data"]["sample"] = 3
    with pytest.raises(ScenarioError, match=r"data\.sample"):
        build_scenario(d)


@pytest.mark.parametrize("family", ["maze", "nyc-taxi"])
@pytest.mark.parametrize("block", sorted(TEST_BLOCKS))
def test_test_seeds_refused_from_file_and_override(family: str, block: str) -> None:
    seeds = TEST_BLOCKS[block]
    for s in (seeds.start, seeds.stop - 1):
        with pytest.raises(ScenarioError, match="held-out test block") as exc:
            build_scenario(_data(family, seed=s))  # scenario.seed
        assert not isinstance(exc.value, DataUnavailableError)
        with pytest.raises(ScenarioError, match="held-out test block"):
            build_scenario(_data(family, seed=10_020), seed=s)  # the --seed override


def test_guard_runs_before_any_data_is_read(tmp_path: Path) -> None:
    """An empty root: the test seed is refused, not reported as missing data."""
    with pytest.raises(ScenarioError, match="held-out test block") as exc:
        build_scenario(_data("maze", root=tmp_path, seed=20_300))
    assert not isinstance(exc.value, DataUnavailableError)


@pytest.mark.parametrize("family", ["maze", "nyc-taxi"])
def test_missing_local_data_is_data_unavailable(tmp_path: Path, family: str) -> None:
    """Committed files present, git-ignored processed data absent → DataUnavailableError."""
    for rel in (e7.FIDELITY_TOML, e7.MAZE_MANIFEST, e7.NYC_MANIFEST):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, tmp_path / rel)
    with pytest.raises(DataUnavailableError, match="run `python -m robocoord data prepare"):
        build_scenario(_data(family, root=tmp_path))


@pytest.mark.parametrize("family", ["maze", "nyc-taxi"])
def test_missing_committed_files_are_not_data_unavailable(tmp_path: Path, family: str) -> None:
    """A wrong root (no committed manifest) is a configuration error, never a skip."""
    with pytest.raises(ScenarioError, match="committed file not found") as exc:
        build_scenario(_data(family, root=tmp_path))
    assert not isinstance(exc.value, DataUnavailableError)


# ------------------------------------------------------------------ local data
@pytest.mark.skipif(not HAVE_MAZE, reason="local processed maze data not present (git-ignored)")
def test_maze_file_reproduces_the_e7_maze_family_instance() -> None:
    family = e7.MazeFamily.load(ROOT)
    for s in (10_020, 10_021, 10_099):
        got = load_scenario(FILES["maze"], seed=s)
        ref = family.sample(s)
        assert (got.name, got.seed) == ("data-maze", s)
        assert spec_sha256(replace(got, name=ref.name, description=ref.description)) == \
            spec_sha256(ref)  # fmt: skip


@pytest.mark.skipif(not HAVE_NYC, reason="local processed NYC data not present (git-ignored)")
def test_nyc_file_reproduces_the_e7_nyc_family_instance() -> None:
    from robocoord.data.nyc import NycTaskSource

    src = NycTaskSource(ROOT / e7.NYC_PROCESSED, ROOT / e7.NYC_MANIFEST, ROOT / e7.FIDELITY_TOML)
    for s in (10_020, 10_021, 10_099):
        got = load_scenario(FILES["nyc-taxi"], seed=s)
        ref = src.sample(s)
        assert (got.name, got.seed) == ("data-nyc", s)
        assert spec_sha256(replace(got, name=ref.name, description=ref.description)) == \
            spec_sha256(ref)  # fmt: skip


@pytest.mark.skipif(not HAVE_MAZE, reason="local processed maze data not present (git-ignored)")
def test_maze_integrity_failure_is_not_data_unavailable(tmp_path: Path) -> None:
    """A changed map is an integrity error (ScenarioError), never treated as absent data."""
    for rel in (e7.FIDELITY_TOML, e7.MAZE_MANIFEST, e7.MAZE_SELECTION):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, tmp_path / rel)
    pool = e7.MazeFamily.load(ROOT).pool
    for m in pool:
        dst = tmp_path / e7.MAZE_SELECTION.parent / m
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / e7.MAZE_SELECTION.parent / m, dst)
    victim = tmp_path / e7.MAZE_SELECTION.parent / pool[0]
    victim.write_text(victim.read_text("utf-8") + "\n", "utf-8")
    with pytest.raises(ScenarioError, match="integrity check") as exc:
        build_scenario(_data("maze", root=tmp_path))
    assert not isinstance(exc.value, DataUnavailableError)


@pytest.mark.parametrize("family", ["maze", "nyc-taxi"])
def test_cli_validate_runs_both_files(family: str) -> None:
    if not (HAVE_MAZE if family == "maze" else HAVE_NYC):
        pytest.skip("local processed data not present (git-ignored)")
    cp = subprocess.run([sys.executable, "-m", "robocoord", "validate", "--scenario",
                         str(FILES[family])], cwd=ROOT, capture_output=True, text=True)  # fmt: skip
    assert cp.returncode == 0, cp.stderr
    assert cp.stdout.startswith(f"OK: data-{'maze' if family == 'maze' else 'nyc'}")
