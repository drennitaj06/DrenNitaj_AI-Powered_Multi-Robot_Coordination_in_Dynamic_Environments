"""X-9: the viewer shows the real engine state, replays traces faithfully and survives every
interactive control (headless, SDL dummy driver)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from robocoord.viz.frames import LiveSession, ReplaySession, ViewConfig, committed_model

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[3]
# The median policies are committed in models/ (Issue #8, ADR-9), so these tests also run on CI.
HAVE_MAPPO3 = committed_model("mappo", 3, ROOT) is not None
HAVE_IPPO3 = committed_model("ippo", 3, ROOT) is not None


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


def _overlays(f: object) -> tuple[object, ...]:
    return (f.deviated, f.shielded, f.event_cells, f.num_priorities)  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    ("cfg", "kind"),
    [
        (ViewConfig("level:full", 10_020, controller="baseline"), "event_cells"),
        (
            ViewConfig(
                str(ROOT / "configs/scenarios/shield_corridor.toml"),
                10_020,
                controller="reference",
                shield=True,
            ),
            "shielded",
        ),
    ],
)
def test_overlays_are_identical_live_and_in_replay(cfg: ViewConfig, kind: str,
                                                   tmp_path: Path) -> None:  # fmt: skip
    trace = tmp_path / "t.jsonl"
    live = _run_to_end(cfg, trace)
    rep = ReplaySession(trace).frames
    assert [_overlays(f) for f in live] == [_overlays(f) for f in rep]
    assert any(getattr(f, kind) for f in live)  # the overlay of interest actually occurs


def test_deviation_is_a_t3_planner_call() -> None:
    from robocoord.viz.frames import deviated_robots

    plans = [
        [0, "T1", "ok", 0, 5],
        [2, "T3", "ok", 0, 4],
        [2, "T3", "ok", 0, 4],
        [1, "T8", "ok", 0, 3],
    ]
    assert deviated_robots(plans) == [2]
    assert deviated_robots([]) == []


@pytest.mark.skipif(not HAVE_MAPPO3, reason="committed model models/mappo_seed3.pt not present")
def test_learned_deviations_are_identical_live_and_in_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("torch")
    monkeypatch.chdir(ROOT)
    trace = tmp_path / "t.jsonl"
    live = _run_to_end(ViewConfig("level:full", 10_021, controller="mappo", policy_seed=3), trace)
    rep = ReplaySession(trace).frames
    assert any(f.deviated for f in live)  # type: ignore[attr-defined]
    assert [f.deviated for f in live] == [f.deviated for f in rep]  # type: ignore[attr-defined]


def test_a_trace_closed_mid_episode_replays_as_not_completed(tmp_path: Path) -> None:
    trace = tmp_path / "t.jsonl"
    s = LiveSession(ViewConfig("level:full", 10_020), trace=trace)
    for _ in range(12):
        s.step()
    s.close()  # stopped before the end: no summary record
    rep = ReplaySession(trace)
    assert len(rep.frames) == 13 and not rep.complete and not rep.frames[-1].done


def test_map_event_cells_follow_block_and_unblock(tmp_path: Path) -> None:
    from robocoord.sim.trace import read_trace

    trace = tmp_path / "t.jsonl"
    cfg = ViewConfig(str(ROOT / "configs/scenarios/planning_detour.toml"), 10_020)
    frames = _run_to_end(cfg, trace)
    blocked: set[tuple[int, int]] = set()
    opened: set[tuple[int, int]] = set()
    initial = {}
    head = read_trace(trace)[0]
    h = len(head["map"])
    for ri, row in enumerate(head["map"]):
        for x, ch in enumerate(row):
            initial[(x, h - 1 - ri)] = ch == "@"
    for rec, f in zip(read_trace(trace)[1:], frames[1:], strict=False):
        for x, y, kind in rec.get("map_events", []):
            (blocked if kind == "block" else opened).add((x, y))
            if kind == "block" and not initial[(x, y)]:
                assert ((x, y), True) in f.event_cells  # type: ignore[attr-defined]
            if kind == "unblock" and not initial[(x, y)]:
                assert all(c != (x, y) for c, _ in f.event_cells)  # type: ignore[attr-defined]
    assert blocked and opened  # the scenario blocks and reopens cells


@pytest.mark.parametrize(
    "args",
    [
        ["--scenario", "configs/scenarios/data_maze.toml", "--seed", "20300"],  # E7 test seed
        ["--seed", "20500"],  # E5 test seed on a level scenario
        ["--scenario", "level:nope"],
        ["--scenario", "configs/scenarios/does_not_exist.toml"],
        ["--controller", "baseline", "--supervisor", "rsd"],
        ["--replay", "does_not_exist.jsonl"],
    ],
)
def test_view_startup_errors_are_reported_without_traceback(
    args: list[str], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("pygame")
    from robocoord.cli import main

    monkeypatch.chdir(ROOT)
    assert main(["view", *args, "--headless-steps", "1"]) == 2
    err = capsys.readouterr().err
    assert err.startswith("viewer error:") and "Traceback" not in err


def test_replay_of_a_file_that_is_not_a_trace_is_refused(tmp_path: Path) -> None:
    bad = tmp_path / "bad.jsonl"
    bad.write_text("{}\n", "utf-8")
    with pytest.raises(ValueError, match="not a robocoord trace"):
        ReplaySession(bad)


@pytest.mark.parametrize("seed", [20_300, 20_349, 20_400, 20_419, 20_500, 20_549])
def test_every_viewer_scenario_refuses_test_seeds(seed: int) -> None:
    from robocoord.scenario.spec import ScenarioError

    for scenario in ("level:full", str(ROOT / "configs/scenarios/preemption.toml")):
        with pytest.raises(ScenarioError, match="held-out test block"):
            LiveSession(ViewConfig(scenario, seed))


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


@pytest.mark.skipif(not HAVE_IPPO3, reason="committed model models/ippo_seed3.pt not present")
def test_learned_controller_with_supervisor_and_shield(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("torch")
    monkeypatch.chdir(ROOT)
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


def test_next_seed_never_reaches_a_test_seed() -> None:
    """N on the last seed before the E5 block is refused in the panel; the episode stays."""
    pytest.importorskip("pygame")
    from robocoord.viz.app import Viewer

    v = Viewer(ViewConfig("level:static", 20_499), headless=True, size=(900, 600))
    assert v.key("n")
    v.render()
    assert "held-out test block E5" in v.message
    assert v.cfg is not None and v.cfg.seed == 20_499 and v.session is not None


def test_legend_lists_every_overlay_and_renders_in_both_modes(tmp_path: Path) -> None:
    pytest.importorskip("pygame")
    from robocoord.viz.app import LEGEND, Viewer

    kinds = {k for k, _ in LEGEND}
    assert {"conflict", "supervisor", "shield", "deviation", "event", "priority", "path"} <= kinds
    trace = tmp_path / "t.jsonl"
    cfg = ViewConfig(str(ROOT / "configs/scenarios/shield_corridor.toml"), 10_020,
                     controller="reference", shield=True)  # fmt: skip
    v = Viewer(cfg, headless=True, size=(1200, 820), trace=trace)
    while not v.frame().done:
        v.step()
        v.render()  # every overlay type that occurs is drawn without error
    assert v.session is not None
    v.session.close()
    r = Viewer(replay=trace, headless=True, size=(1200, 820))
    while r.index < len(r.replay.frames) - 1:  # type: ignore[union-attr]
        r.step()
        r.render()
