"""Dashboard experiment campaign (``tools/dashboard_campaign/campaign.py``): the approved matrix.

The campaign's evidence is produced by running the real dashboard; these tests check only the
pure plan builder: the counts the student approved, the exclusions, the sample checks and the
run identifiers. No browser or server is started."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "dashboard_campaign"))

import campaign  # noqa: E402

POLICIES = {"madql": 2, "mappo": 3, "ippo": 3}
SCENARIOS = {  # value: moving obstacles (the dashboard catalogue's order)
    "level:static": 0,
    "level:obstacles": 8,
    "level:full": 8,
    "configs/scenarios/preemption.toml": 1,
    "configs/scenarios/planning_detour.toml": 1,
    "configs/scenarios/occupied_goal.toml": 1,
    "configs/scenarios/data_maze.toml": 8,
    "configs/scenarios/data_nyc.toml": 8,
    "configs/scenarios/corridor_queue.toml": 0,
    "configs/scenarios/demo_delivery.toml": 2,
    "configs/scenarios/headon_single_lane.toml": 0,
    "configs/scenarios/headon_two_lane.toml": 0,
    "configs/scenarios/random_warehouse.toml": 4,
    "configs/scenarios/rooms_dynamic.toml": 4,
    "configs/scenarios/shield_corridor.toml": 1,
}


def _options(extra_unavailable: bool = False) -> dict[str, Any]:
    scen = [
        {"value": v, "available": True, "info": {"dynamic_obstacles": n}}
        for v, n in SCENARIOS.items()
    ]
    if extra_unavailable:
        scen.append({"value": "configs/scenarios/x.toml", "available": False, "reason": "no data"})
    return {"scenarios": scen}


def test_the_approved_counts() -> None:
    plan = campaign.build_plan(_options(), POLICIES)
    assert plan["valid_combinations"] == 15 * 4 * 16 == 960
    assert plan["counts"] == {
        "main": 788,
        "check-obstacle-free-shield": 8,
        "check-baseline-shield": 11,
        "repeat": 10,
        "total": 817,
        "not_run_redundant": 153,
    }
    assert plan["obstacle_free"] == [v for v, n in SCENARIOS.items() if n == 0]
    # every valid combination is either executed or listed with its reason
    executed = {r["id"] for r in plan["runs"] if r["kind"] != "repeat"}
    assert len(executed) + len(plan["not_run"]) == 960
    assert all(x["reason"] and x["same_as"] in executed for x in plan["not_run"])


def test_rules_and_identifiers() -> None:
    plan = campaign.build_plan(_options(extra_unavailable=True), POLICIES)
    runs = plan["runs"]
    assert len({r["id"] for r in runs}) == len(runs)
    assert plan["unavailable_scenarios"] == [
        {"scenario": "configs/scenarios/x.toml", "reason": "no data"}
    ]
    for r in runs:
        c = r["config"]
        assert c["seed"] == 10_020 and c["record"] is True
        if c["controller"] in ("baseline", "reference"):
            assert c["supervisor"] is False and c["policy_seed"] is None
        else:
            assert c["policy_seed"] == POLICIES[c["controller"]]
        assert r["id"] == campaign.run_id(
            c["scenario"],
            c["planner"],
            c["allocator"],
            c["controller"],
            c["policy_seed"],
            c["supervisor"],
            c["shield"],
            repeat=r["kind"] == "repeat",
        )
        if r["kind"] != "main":
            twin = next(x for x in runs if x["id"] == r["compare_with"])
            assert twin["kind"] == "main"


def test_sample_checks_cover_the_settings() -> None:
    plan = campaign.build_plan(_options(), POLICIES)
    free = [r["config"] for r in plan["runs"] if r["kind"] == "check-obstacle-free-shield"]
    settings = {(c["controller"], c["supervisor"]) for c in free}
    assert len(settings) == 8 and all(c["shield"] for c in free)
    pairs = [(c["planner"], c["allocator"]) for c in free]
    assert all(pairs.count(p) == 2 for p in campaign.COMBOS)
    base = [r["config"] for r in plan["runs"] if r["kind"] == "check-baseline-shield"]
    assert {c["scenario"] for c in base} == {v for v, n in SCENARIOS.items() if n > 0}
    assert all(c["controller"] == "baseline" and c["shield"] for c in base)
