"""X-9: the viewer shows the real engine state, replays traces faithfully and survives every
interactive control (headless, SDL dummy driver)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from robocoord.viz.frames import LiveSession, ReplaySession, ViewConfig

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[3]
HAVE_CKPT = (ROOT / "results/dev6a/l1_selection/frozen/selections.json").is_file()


def _run_to_end(cfg: ViewConfig, trace: Path) -> list[object]:
    s = LiveSession(cfg, trace=trace)
    frames = [s.frame]
    while not s.frame.done:
        frames.append(s.step())
    s.close()
    return frames


def test_replay_reproduces_live_frames(tmp_path: Path) -> None:
    trace = tmp_path / "t.jsonl"
    live = _run_to_end(ViewConfig("level:full", 10_020, controller="baseline"), trace)
    rep = ReplaySession(trace).frames
    assert len(rep) == len(live)
    for a, b in zip(live, rep, strict=True):
        assert (a.t, a.rows, a.obstacles) == (b.t, b.rows, b.obstacles)  # type: ignore[attr-defined]
        assert [(r.pos, r.mode, r.task) for r in a.robots] == [  # type: ignore[attr-defined]
            (r.pos, r.mode, r.task) for r in b.robots
        ]
        assert {k.id: (k.status, k.robot if k.status != "delivered" else None)
                for k in a.tasks if k.status != "unreleased"} == {  # type: ignore[attr-defined]
            k.id: (k.status, k.robot if k.status != "delivered" else None)
            for k in b.tasks if k.status != "unreleased"
        }  # fmt: skip
        assert sorted(a.conflicts) == sorted(b.conflicts)  # type: ignore[attr-defined]
    assert rep[-1].done and not rep[-1].paths_available


def test_live_frame_carries_paths_goals_and_hud() -> None:
    s = LiveSession(ViewConfig("level:obstacles", 10_021, planner="astar"))
    f = s.step()
    assert f.t == 1 and f.paths_available
    assert any(r.path for r in f.robots) and any(r.goal for r in f.robots)
    assert f.hud["collisions"] == 0 and f.hud["planner_calls"] is not None


def test_supervisor_is_rejected_for_rule_based_controllers() -> None:
    with pytest.raises(ValueError, match="learned"):
        LiveSession(ViewConfig(controller="baseline", supervisor=True))


def test_toml_scenario_runs() -> None:
    s = LiveSession(ViewConfig(str(ROOT / "configs/scenarios/headon_two_lane.toml"), 0,
                               controller="reference"))  # fmt: skip
    assert s.step().t == 1


@pytest.mark.skipif(not HAVE_CKPT, reason="local checkpoints not present")
def test_learned_controller_with_supervisor_and_shield() -> None:
    s = LiveSession(ViewConfig(controller="ippo", policy_seed=3, supervisor=True, shield=True))
    for _ in range(5):
        f = s.step()
    assert f.t == 5 and f.hud["supervisor_changes"] is not None
    assert f.hud["shield_interventions"] is not None


def test_view_without_pygame_is_a_configuration_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import importlib.util

    from robocoord.cli import main

    real = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util, "find_spec", lambda name, *a: None if name == "pygame" else real(name, *a)
    )
    assert main(["view", "--headless-steps", "1"]) == 2
    assert 'pip install -e ".[viz]"' in capsys.readouterr().err


def test_headless_viewer_keys_and_render(tmp_path: Path) -> None:
    pytest.importorskip("pygame")
    from robocoord.viz.app import Viewer

    v = Viewer(ViewConfig("level:full", 10_020), headless=True, size=(900, 600))
    for k in ("right", "right", "space", "+", "-", "l", "g", "h", "p", "a", "n", "r", "s", "v"):
        assert v.key(k)
        v.render()
    assert "learned" in v.message  # 'v' on the baseline is refused and shown, not a crash
    assert v.cfg is not None and v.cfg.shield and v.cfg.seed == 10_021
    assert v.cfg.planner == "rrtstar" and v.cfg.allocator == "sequential"
    assert not v.key("escape")
    trace = tmp_path / "t.jsonl"
    _run_to_end(ViewConfig("level:static", 10_022), trace)
    r = Viewer(replay=trace, headless=True, size=(900, 600))
    r.key("right")
    r.key("right")
    r.key("left")
    assert r.index == 1
    surf = r.render()
    assert surf.get_size() == (900, 600)
