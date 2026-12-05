"""``simulate --supervisor off|rsd`` (Issue #8, Phase D): R+S+D is opt-in for learned controllers
with an allocator; omitting the option (or ``off``) leaves every run unchanged."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from robocoord.cli import main

ROOT = Path(__file__).resolve().parents[2]
SCENARIO = str(ROOT / "configs/scenarios/preemption.toml")
MAPPO = str(ROOT / "models/mappo_seed3.pt")
BASE = ["simulate", "--scenario", SCENARIO, "--planner", "astar", "--allocator", "auction"]


def _trace(tmp_path: Path, name: str, extra: list[str]) -> bytes:
    out = tmp_path / f"{name}.jsonl"
    assert main([*BASE, *extra, "--no-animate", "--trace", str(out)]) == 0
    return out.read_bytes()


@pytest.mark.parametrize("controller", ["baseline", "reference"])
def test_supervisor_off_equals_omitting_the_option(controller: str, tmp_path: Path) -> None:
    ctrl = ["--controller", controller]
    assert _trace(tmp_path, "a", ctrl) == _trace(tmp_path, "b", [*ctrl, "--supervisor", "off"])


def test_learned_run_without_the_option_is_unchanged(tmp_path: Path) -> None:
    pytest.importorskip("torch")
    ctrl = ["--controller", "ppo", "--checkpoint", MAPPO]
    assert _trace(tmp_path, "a", ctrl) == _trace(tmp_path, "b", [*ctrl, "--supervisor", "off"])


@pytest.mark.parametrize(
    "args",
    [
        ["--controller", "baseline", "--supervisor", "rsd"],  # rule-based controller
        ["--controller", "reference", "--supervisor", "rsd"],
        ["--controller", "ppo", "--checkpoint", MAPPO, "--supervisor", "rsd", "--deadlock", "off"],
    ],
)
def test_invalid_rsd_combinations_exit_2(
    args: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    assert main([*BASE, *args, "--no-animate"]) == 2
    assert "configuration error: supervisor" in capsys.readouterr().err


def test_rsd_needs_an_allocator(capsys: pytest.CaptureFixture[str]) -> None:
    args = ["simulate", "--scenario", SCENARIO, "--planner", "astar", "--controller", "ppo",
            "--checkpoint", MAPPO, "--supervisor", "rsd", "--no-animate"]  # fmt: skip
    assert main(args) == 2
    assert "needs --allocator" in capsys.readouterr().err


def test_rsd_attaches_the_supervisor_and_the_resolver(capsys: pytest.CaptureFixture[str]) -> None:
    pytest.importorskip("torch")
    for args, sup in ((["--supervisor", "rsd"], True), ([], False)):
        assert main([*BASE, "--controller", "ppo", "--checkpoint", MAPPO, *args, "--json"]) == 0
        extra = json.loads(capsys.readouterr().out)["extra"]
        assert ("supervisor" in extra) is sup and ("deadlock" in extra["planning"]) is sup
        if sup:
            assert extra["supervisor"]["mode"] == "R+S"
