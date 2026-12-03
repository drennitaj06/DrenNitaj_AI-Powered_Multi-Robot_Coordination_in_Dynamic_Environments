"""E1-maze analysis on synthetic records: outcome bookkeeping, maze-clustered intervals, budget
nesting, path quality and distance bins."""

from __future__ import annotations

from typing import Any

import pytest

from robocoord.experiments import e1_maze_analysis as e1m

BUDGETS = {"rrtstar-500": 1, "rrtstar-2000": 2, "rrtstar-5000": 3}  # solves pairs < threshold


def _records() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """2 sizes × 2 mazes (1 perfect, 1 imperfect) × 4 pairs × 4 planners."""
    recs = []
    sel: dict[str, Any] = {"maps_by_side": {}, "details": {}, "e7_pool": ["maps/e7.map"]}
    for size in (5, 7):
        maps = [f"maps/p{size}.map", f"maps/i{size}.map"]
        sel["maps_by_side"][str(size)] = maps
        sel["details"][str(size)] = [{"map": maps[0], "kind": "perfect"},
                                     {"map": maps[1], "kind": "imperfect"}]  # fmt: skip
        for m in (0, 1):
            for pair in range(4):
                for pl in e1m.PLANNERS:
                    solved = pl == "astar" or pair < BUDGETS[pl] + m
                    bfs = 4 + pair
                    met: dict[str, Any] = {
                        "start": [0, pair], "goal": [3, pair], "bfs_steps": bfs,
                        "euclid_lower_bound": 3.0, "free_cells": 20, "time_s": 0.001,
                        "counters": {"expansions": 5, "iterations": 10, "tree_size": 2},
                    }  # fmt: skip
                    if solved:
                        met.update(path_steps=bfs if pl == "astar" else bfs + 1,
                                   step_gap=1.0 if pl == "astar" else (bfs + 1) / bfs,
                                   length=float(bfs))  # fmt: skip
                    recs.append({"run_id": f"{size}|{m}|{pair}|{pl}", "wall_s": 0.002,
                                 "outcome": "ok" if solved else "budget_exhausted",
                                 "params": {"family": "maze", "size": size, "map": m,
                                            "pair": pair, "planner": pl},
                                 "metrics": met})  # fmt: skip
    return recs, sel


def test_cluster_rate_counts_and_interval() -> None:
    est = e1m.cluster_rate([[[True, True], [False, False]], [[True, False]]], n_boot=2000)
    assert (est["k"], est["n"], est["clusters"]) == (3, 6, 3)
    assert est["rate"] == pytest.approx(0.5) and est["low"] <= 0.5 <= est["high"]
    single = e1m.cluster_rate([[[True, True, False]]], n_boot=500)
    assert single["low"] == single["high"] == pytest.approx(2 / 3)  # one cluster: no spread


def test_verify_counts_pairing_and_nesting() -> None:
    recs, sel = _records()
    factors = {"size": [5, 7], "map": [0, 1], "pair": [0, 1, 2, 3], "planner": list(e1m.PLANNERS)}
    spec = {"factors": factors, "timeout_s": 30.0, "seed_base": 1}
    v = e1m.verify(recs, spec, sel, {})
    assert v["records"] == v["expected"] == 64 and v["unique_run_ids"] == 64
    assert v["planners_paired_on_same_query"] and v["budget_nesting_violations"] == 0
    assert v["astar_all_ok_and_optimal"] and v["maps_all_e1_selected"] and v["e7_maps_used"] == 0
    assert v["outcomes"]["budget_exhausted"] > 0 and v["outcomes"]["error"] == 0
    broken = [dict(r) for r in recs]
    for r in broken:  # solve a pair at 500 but not at 2 000: a nesting violation
        if r["run_id"] == "5|0|2|rrtstar-500":  # 2 000 does not solve pair 2
            r["outcome"] = "ok"
    assert e1m.verify(broken, spec, sel, {})["budget_nesting_violations"] == 1


def test_tables_keep_denominators_and_selection_effect() -> None:
    recs, sel = _records()
    kind = e1m.kind_of(sel)
    out = {r["planner"]: r for r in e1m.outcome_table(recs)}
    assert out["astar"]["ok"] == 16 and out["rrtstar-500"]["budget_exhausted"] == 16 - 6
    succ = e1m.success_table(recs, kind)
    cell = next(r for r in succ if r["planner"] == "rrtstar-500" and r["size"] == 5
                and r["kind"] == "both")  # fmt: skip
    assert (cell["k"], cell["n"], cell["clusters"]) == (3, 8, 2)
    budget = [r for r in e1m.budget_table(recs, kind) if r["size"] == 5]
    assert [r["newly_solved"] for r in budget] == [3, 2, 2]
    q = next(r for r in e1m.quality_table(recs) if r["planner"] == "rrtstar-500" and r["size"] == 5)
    assert q["solved"] == 3 and q["steps_over_astar_max"] > 1
    assert q["bfs_median_solved"] <= q["bfs_median_all"]  # solved queries are the short ones


def test_bfs_bins_cover_every_distance() -> None:
    for d, lab in ((1, "1-10"), (10, "1-10"), (11, "11-20"), (160, "81-160"), (161, ">160")):
        assert e1m.bfs_bin({"metrics": {"bfs_steps": d}}) == lab
