"""Browser dashboard state model (``robocoord.dashboard.model``).

The dashboard must show the engine's own numbers: these tests check that the counters derived from
the step records equal the engine summary, that a recorded episode replays to exactly the same
series and event log, that every record field is reported, and that the controls follow the
viewer's semantics (restart from t = 0, no mid-episode switching, refusals reported)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from robocoord.dashboard import model
from robocoord.dashboard.model import Dashboard, Timeline
from robocoord.scenario.spec import ScenarioError


@pytest.fixture
def out_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(model, "OUT", tmp_path)  # recorded traces never go to results/
    return tmp_path


def _header() -> dict[str, Any]:
    return {
        "type": "header",
        "max_steps": 50,
        "robots": [[0, 0], [2, 0]],
        "tasks": [[0, 1, 1, 3, 3, 2, 0]],
    }


def test_timeline_reports_every_record_field() -> None:
    tl = Timeline.from_header(_header())
    rec = {
        "type": "step",
        "t": 1,
        "robots": [[1, 0, "P", 0], [2, 0, "I", -1]],
        "obstacles": [[5, 5]],
        "events": [["RRv", ["r0", "r1"], [1]], ["ROv", ["o0", "r0"], [0]]],
        "released": [0],
        "assigned": [[0, 0]],
        "picked": [],
        "delivered": [],
        "new_tasks": [[1, 4, 4, 0, 0, 3, 1]],
        "unassigned": [1],
        "map_events": [[3, 3, "block"]],
        "plans": [[0, "T1", "ok", 0, 4], [1, "T2", "ok", 1, 6]],
        "alloc": {"triggers": ["release"], "assigned": [[0, 0]], "unassigned": []},
        "supervisor": [[0, "recovery", "S", "R"]],
        "shield": [[1, "L", [1, 0], "predicted"]],
        "deadlock": [["detected_persistent", [0, 1], None, None]],
        "endpoint": [["parking_started", 1, [4, 0]]],
    }
    tl.add(rec, wall_ms=2.5)
    s = tl.series[-1]
    assert (s["released"], s["tasks_known"], s["open"]) == (1, 2, 1)
    assert s["conflicts"] == 2 and s["by_kind"]["RRv"] == 1 and s["by_kind"]["ROv"] == 1
    assert (s["planner_calls"], s["replans"], s["by_trigger_cum"]) == (2, 1, {"T1": 1, "T2": 1})
    assert (s["supervisor"], s["shield"], s["map_events"], s["deadlock"], s["endpoint"]) == (
        1,
        1,
        1,
        1,
        1,
    )
    assert (s["idle"], s["to_pickup"], s["moved"], s["waiting"]) == (1, 1, 1, 0)
    assert s["wall_ms"] == 2.5
    f = tl.flags[-1]
    assert f["supervisor"] == [0] and f["shield"] == [1] and f["map"] == [[3, 3, "block"]]
    assert f["deadlock"] == [0, 1] and f["endpoint"] == [1]
    kinds = {e["kind"] for e in tl.events}
    assert kinds >= {
        "task",
        "map",
        "alloc",
        "plan",
        "conflict",
        "supervisor",
        "shield",
        "deadlock",
        "endpoint",
        "info",
    }
    stats = tl.robot_stats(1)
    assert stats[0]["moves"] == 1 and stats[0]["conflicts"] == 2 and stats[0]["supervisor"] == 1
    assert stats[1]["shield"] == 1 and stats[1]["planner_calls"] == 1
    # a busy robot that does not move is counted as waiting
    quiet = (
        "events",
        "supervisor",
        "shield",
        "plans",
        "new_tasks",
        "released",
        "map_events",
        "deadlock",
        "endpoint",
    )
    tl.add({**rec, "t": 2, **{k: [] for k in quiet}})
    assert tl.series[-1]["waiting"] == 1 and tl.flags[-1]["waiting"] == [0]
    assert len(tl.trails(2)[0]) == 3


def test_live_counters_equal_the_engine_summary(out_dir: Path) -> None:
    d = Dashboard()
    d.load_live({"scenario": "level:full", "seed": 10_020, "shield": True})
    for _ in range(80):
        d.control("step")
    st = d.state(-1, 0, 0, "")
    r, e = st["metrics"]["records"], st["metrics"]["engine"]
    assert st["frame"]["t"] == 80 and st["status"] == "paused"
    assert r["released"] == e["tasks_released"] and r["delivered"] == e["tasks_delivered"]
    assert r["conflicts_cum"] == e["conflicts_total"] and r["by_kind_cum"] == e["conflicts"]
    assert r["planner_calls_cum"] == e["planner_calls"]
    assert r["shield_cum"] == (e["shield"] or {}).get("interventions", 0)
    assert sum(r["by_trigger_cum"].values()) == r["planner_calls_cum"]
    assert e["physical_collisions"] == 0
    assert st["config"]["source"] == "live engine" and st["config"]["shield"] is True
    assert st["frame"]["rows"] and len(st["series"]) == 81 and st["events"]


def test_a_recorded_episode_replays_to_the_same_series_and_log(out_dir: Path) -> None:
    d = Dashboard()
    d.load_live(
        {"scenario": "configs/scenarios/planning_detour.toml", "seed": 10_020, "record": True}
    )
    d.control("speed", 0)
    while not d.live.engine.done:  # type: ignore[union-attr]
        d.control("step")
    live = d.timeline
    trace = d.config_extra["record"]
    assert trace and Path(trace).parent == out_dir / "traces"
    assert d.runs and d.runs[-1]["trace"] == trace
    d.load_replay(trace)
    rep = d.timeline
    assert live is not None and rep is not None and live is not rep
    strip = [{k: v for k, v in row.items() if k != "wall_ms"} for row in live.series]
    assert strip == [{k: v for k, v in row.items() if k != "wall_ms"} for row in rep.series]
    assert [e["text"] for e in live.events] == [e["text"] for e in rep.events]
    assert live.positions == rep.positions and live.robot_counts == rep.robot_counts
    d.control("seek", len(rep.series) - 1)
    st = d.state(-1, 0, 0, "")
    assert st["status"] == "replay-end" and st["metrics"]["trace_summary"] is not None
    assert (
        st["metrics"]["trace_summary"]["tasks_delivered"] == st["metrics"]["records"]["delivered"]
    )
    assert st["frame"]["paths_available"] is False  # reference paths are not stored in traces
    d.control("back")
    assert d.state(-1, 0, 0, "")["cursor"] == len(rep.series) - 2


def test_controls_follow_the_viewer_semantics(out_dir: Path) -> None:
    d = Dashboard()
    with pytest.raises(RuntimeError, match="load"):
        d.control("play")
    d.load_live(
        {
            "scenario": "configs/scenarios/demo_delivery.toml",
            "seed": 10_020,
            "allocator": "sequential",
        }
    )
    for _ in range(5):
        d.control("step")
    with pytest.raises(ValueError, match="replay only"):
        d.control("back")
    with pytest.raises(ValueError, match="replay only"):
        d.control("seek", 2)
    epoch = d.epoch
    d.control("reset")  # rebuilds the same configuration from t = 0
    st = d.state(-1, 0, 0, "")
    assert st["frame"]["t"] == 0 and d.epoch > epoch and st["config"]["allocator"] == "sequential"
    with pytest.raises(ValueError, match="speed"):
        d.control("speed", -1)
    with pytest.raises(ValueError, match="unknown action"):
        d.control("jump")


def test_refusals_are_reported_not_hidden(out_dir: Path) -> None:
    d = Dashboard()
    with pytest.raises(ScenarioError, match="test block"):
        d.load_live({"scenario": "level:full", "seed": 20_500})  # E5 test seed
    with pytest.raises(ValueError, match="learned controllers only"):
        d.load_live({"scenario": "level:full", "controller": "baseline", "supervisor": True})
    with pytest.raises(ValueError, match="unknown planner"):
        d.load_live({"planner": "dijkstra"})
    with pytest.raises(FileNotFoundError):
        d.load_replay(str(out_dir / "missing.jsonl"))
    assert d.timeline is None and not list(out_dir.glob("traces/*.jsonl"))


def test_learned_controller_with_rsd_runs_the_evaluation_composition(out_dir: Path) -> None:
    pytest.importorskip("torch")
    if model.missing_checkpoint("mappo", 3) is not None:
        pytest.skip("committed MAPPO median policy not present")
    d = Dashboard()
    d.load_live(
        {
            "scenario": "level:full",
            "seed": 10_020,
            "controller": "mappo",
            "policy_seed": 3,
            "supervisor": True,
        }
    )
    for _ in range(10):
        d.control("step")
    st = d.state(-1, 0, 0, "")
    cfg = st["config"]
    assert cfg["rsd"] is True and cfg["deadlock_resolver"] is True and cfg["policy_seed"] == 3
    sup = st["metrics"]["engine"]["supervisor"]
    assert sup is not None and sup["robot_steps"] == 10 * st["metrics"]["robots"]
    assert st["metrics"]["records"]["supervisor_cum"] == sup["modified_robot_steps"]


def test_options_report_availability_and_rules() -> None:
    opts = model.build_options()
    values = {s["value"] for s in opts["scenarios"]}
    assert {"level:static", "level:obstacles", "level:full"} <= values
    assert all("available" in s for s in opts["scenarios"])
    assert set(opts["policies"]) == {"madql", "mappo", "ippo"}
    assert "learned controllers only" in opts["rules"]["rsd"]
    assert "E5" in opts["test_blocks"]
