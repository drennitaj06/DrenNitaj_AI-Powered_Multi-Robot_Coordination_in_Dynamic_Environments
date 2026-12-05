"""Regression (Issue #8, Phase D): ``simulate`` with a learned controller in text mode used to end
with ``KeyError: 'controller'`` after the episode, because the learned controllers' statistics carry
no ``controller`` key. The summary now names the run's controller; nothing else changes."""

from __future__ import annotations

from pathlib import Path

import pytest

from robocoord.cli import format_extra, main
from robocoord.sim.trace import read_trace

ROOT = Path(__file__).resolve().parents[2]
SCENARIO = str(ROOT / "configs/scenarios/preemption.toml")


@pytest.mark.parametrize(
    ("controller", "checkpoint"),
    [("madql", "models/madql_seed2.pt"), ("ppo", "models/mappo_seed3.pt")],
)
def test_learned_controller_text_mode_completes(
    controller: str, checkpoint: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pytest.importorskip("torch")
    trace = tmp_path / "t.jsonl"
    args = ["simulate", "--scenario", SCENARIO, "--planner", "astar", "--allocator", "auction",
            "--controller", controller, "--checkpoint", str(ROOT / checkpoint), "--no-animate",
            "--trace", str(trace)]  # fmt: skip
    assert main(args) == 0
    out = capsys.readouterr().out
    assert f"(controller: {controller}," in out
    assert f"controller ({controller}): decisions" in out
    records = read_trace(trace)
    assert records[0]["type"] == "header" and records[-1]["type"] == "summary"
    steps = [r for r in records if r["type"] == "step"]
    assert steps and [r["t"] for r in steps] == list(range(1, len(steps) + 1))


def test_statistics_that_name_their_controller_keep_their_name() -> None:
    stats = {"controller": {"controller": "baseline", "decisions": {"move": 3}}}
    assert format_extra(stats, "something-else") == ["controller (baseline): decisions {'move': 3}"]
    assert format_extra(stats) == ["controller (baseline): decisions {'move': 3}"]
