"""X-9 on the viewer demo set (Issue #8): every demo scenario runs live with rendering and replays
its trace; the occupied-goal scenario shows one resolved and one honestly unresolved case.
Entries needing the git-ignored Kaggle data or checkpoints are skipped, never counted as run."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from robocoord.experiments.final_eval import TEST_BLOCKS
from robocoord.viz.frames import (
    DemoEntry,
    LiveSession,
    ReplaySession,
    ViewConfig,
    load_demo_set,
    missing_checkpoint,
    missing_local_data,
)

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[3]
DEMOS = load_demo_set(ROOT / "configs/demo/demo_set.toml")


def test_demo_set_covers_every_required_case() -> None:
    names = {e.name for e in DEMOS}
    assert {"static", "dynamic-obstacles", "priority-conflict", "map-events", "occupied-goal",
            "maze", "nyc"} <= names  # fmt: skip
    assert len(names) == len(DEMOS)
    for e in DEMOS:
        assert not any(e.seed in seeds for seeds in TEST_BLOCKS.values())
        if e.scenario.startswith("level:"):
            assert e.scenario.split(":", 1)[1] in ("static", "obstacles", "full")
        else:
            assert (ROOT / e.scenario).is_file()
    assert {e.name for e in DEMOS if e.requires == "local-data"} == {"maze", "nyc"}


def test_demo_set_refuses_test_seeds_and_unknown_requirements(tmp_path: Path) -> None:
    from robocoord.scenario.spec import ScenarioError

    bad = tmp_path / "d.toml"
    bad.write_text('[[demo]]\nname="x"\ncase="x"\nscenario="level:full"\nseed=20300\n', "utf-8")
    with pytest.raises(ScenarioError, match="held-out test block"):
        load_demo_set(bad)
    bad.write_text('[[demo]]\nname="x"\ncase="x"\nscenario="level:full"\nseed=1\nrequires="y"\n',
                   "utf-8")  # fmt: skip
    with pytest.raises(ValueError, match="unknown requirement"):
        load_demo_set(bad)


@pytest.mark.parametrize("entry", DEMOS, ids=lambda e: e.name)
def test_demo_runs_live_with_rendering_and_replays(
    entry: DemoEntry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(ROOT)
    reason = missing_local_data(entry)
    if reason:
        pytest.skip(reason)
    trace = tmp_path / "t.jsonl"
    s = LiveSession(entry.config(), trace=trace)
    live = [s.frame]
    while not s.frame.done and len(live) <= 20:  # 20 steps, or the whole episode if shorter
        live.append(s.step())
    s.close()
    rep = ReplaySession(trace).frames
    assert len(rep) == len(live) and live[-1].t == len(live) - 1
    for a, b in zip(live, rep, strict=True):
        assert (a.t, a.rows, a.obstacles) == (b.t, b.rows, b.obstacles)
        assert [(r.pos, r.mode, r.task) for r in a.robots] == [
            (r.pos, r.mode, r.task) for r in b.robots
        ]
        assert (a.deviated, a.shielded, a.event_cells) == (b.deviated, b.shielded, b.event_cells)
    pygame = pytest.importorskip("pygame")
    from robocoord.viz.app import Renderer

    pygame.init()
    surf = pygame.Surface((1200, 820))
    renderer = Renderer(pygame)
    for f in (live[-1], rep[-1]):
        renderer.draw(surf, f, entry.name, "paused", [])


@pytest.mark.parametrize(("controller", "seed"), [("madql", 2), ("mappo", 3), ("ippo", 3)])
def test_learned_controllers_run_on_a_demo(controller: str, seed: int,
                                           monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    pytest.importorskip("torch")
    monkeypatch.chdir(ROOT)
    reason = missing_checkpoint(controller, seed)  # the median policies resolve to models/
    if reason:
        pytest.skip(f"checkpoint not present ({reason})")
    entry = next(e for e in DEMOS if e.name == "full-dynamics")
    s = LiveSession(entry.config(controller=controller, policy_seed=seed, supervisor=True))
    for _ in range(10):
        f = s.step()
    assert f.t == 10 and f.hud["collisions"] == 0


def test_occupied_goal_resolves_the_idle_robot_and_reports_the_obstacle() -> None:
    s = LiveSession(ViewConfig(str(ROOT / "configs/scenarios/occupied_goal.toml"), 10_020))
    while not s.frame.done:
        s.step()
    status = {k.id: k.status for k in s.frame.tasks}
    assert status[0] == "delivered"  # the idle robot was parked off the goal
    assert status[1] != "delivered"  # the obstacle never leaves the goal: honestly unresolved
    endpoint = s.engine.summary().to_dict()["extra"]["planning"]["endpoint"]
    assert endpoint["parking_completed"] >= 1
    assert endpoint["blockages_persistent_obstacle"] >= 1
    assert endpoint["unresolved_obstacle_at_end"] == 1
    assert s.frame.hud["collisions"] == 0
