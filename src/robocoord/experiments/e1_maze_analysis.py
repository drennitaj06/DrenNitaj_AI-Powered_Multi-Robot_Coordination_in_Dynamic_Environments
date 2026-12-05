"""E1-maze analysis (Issue #7; protocol Revision 4, A12) and its comparison with E1a.

Reads only: ``results/experiments/e1_maze/{records.jsonl, spec.json, env.json,
run_metadata.json}``, ``data/processed/mazes/selection.json`` (maze kind per map) and, for the
comparison, ``results/experiments/e1a_planners_static_r3/{records.jsonl, spec.json}``. Writes
``analysis.json`` and ``tables.md`` to the output directory. Raw records are never modified.

Outcomes are kept apart: ``ok`` (path found), ``budget_exhausted`` (RRT* completed its iteration
budget without a path: a planner result, not an error), ``timeout`` (30 s cap) and ``error``.

**Unit of uncertainty.** The 20 start–goal pairs of one maze share the maze, so queries are
clustered. Every interval is a 95 % percentile **cluster bootstrap over mazes** (10 000
resamples, seed 0), **stratified by maze kind** (perfect / imperfect) wherever kinds are pooled.
With 5 mazes per kind and size the intervals are coarse; they describe sampling variation among
these mazes, not a population of mazes. E1a intervals resample its 5 maps per family and size.
No significance test is made across the two datasets (different map generators and queries).
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import numpy as np

Record = dict[str, Any]
PLANNERS = ("astar", "rrtstar-500", "rrtstar-2000", "rrtstar-5000")
RRT = PLANNERS[1:]
BUDGET = {"rrtstar-500": 500, "rrtstar-2000": 2000, "rrtstar-5000": 5000}
KINDS = ("perfect", "imperfect")
OUTCOMES = ("ok", "budget_exhausted", "timeout", "error")
#: BFS-distance bins (grid steps) for the distance-conditioned comparison with E1a.
BFS_BINS = ((1, 10), (11, 20), (21, 40), (41, 80), (81, 160), (161, 10**9))
#: Size pairs with nearly equal side (maze side 2d + 1 vs E1a side).
SIZE_PAIRS = ((31, 32), (63, 64), (127, 128))
N_BOOT = 10_000

MAZE = Path("results/experiments/e1_maze")
E1A = Path("results/experiments/e1a_planners_static_r3")
SELECTION = Path("data/processed/mazes/selection.json")


def load(path: Path) -> list[Record]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def p(r: Record, k: str) -> Any:
    return r["params"][k]


def ok(r: Record) -> bool:
    return bool(r["outcome"] == "ok")


# ------------------------------------------------------------------ cluster bootstrap
def cluster_rate(
    groups: Sequence[Sequence[Sequence[bool]]], *, n_boot: int = N_BOOT, seed: int = 0
) -> dict[str, Any]:
    """Pooled success rate with a stratified cluster-bootstrap CI. ``groups`` = strata, each a
    list of clusters (mazes / maps), each a list of outcomes (queries). Each replicate resamples
    the clusters of every stratum with replacement and pools all their queries."""
    strata = [[np.asarray(c, dtype=float) for c in s if len(c)] for s in groups]
    strata = [s for s in strata if s]
    k = int(sum(c.sum() for s in strata for c in s))
    n = int(sum(c.size for s in strata for c in s))
    if n == 0:
        return {"k": 0, "n": 0, "rate": None, "low": None, "high": None, "clusters": 0}
    rng = np.random.default_rng(seed)
    succ = [np.array([c.sum() for c in s]) for s in strata]
    size = [np.array([c.size for c in s]) for s in strata]
    num = np.zeros(n_boot)
    den = np.zeros(n_boot)
    for sc, nc in zip(succ, size, strict=True):
        pick = rng.integers(0, len(sc), size=(n_boot, len(sc)))
        num += sc[pick].sum(axis=1)
        den += nc[pick].sum(axis=1)
    lo, hi = np.quantile(num / den, [0.025, 0.975])
    return {"k": k, "n": n, "rate": k / n, "low": float(lo), "high": float(hi),
            "clusters": sum(len(s) for s in strata)}  # fmt: skip


def _clusters(recs: Sequence[Record], cluster: Callable[[Record], Any],
              stratum: Callable[[Record], Any]) -> list[list[list[bool]]]:  # fmt: skip
    by: dict[Any, dict[Any, list[bool]]] = defaultdict(lambda: defaultdict(list))
    for r in recs:
        by[stratum(r)][cluster(r)].append(ok(r))
    return [list(v.values()) for _, v in sorted(by.items(), key=lambda kv: str(kv[0]))]


# ------------------------------------------------------------------ verification
def verify(recs: Sequence[Record], spec: dict[str, Any], sel: dict[str, Any],
           meta: dict[str, Any]) -> dict[str, Any]:  # fmt: skip
    f = spec["factors"]
    expected = int(np.prod([len(v) for v in f.values()]))
    ids = [r["run_id"] for r in recs]
    maps = {sel["maps_by_side"][str(p(r, "size"))][p(r, "map")] for r in recs}
    e1_maps = {m for v in sel["maps_by_side"].values() for m in v}
    groups: dict[tuple[int, int, int], list[Record]] = defaultdict(list)
    for r in recs:
        groups[(p(r, "size"), p(r, "map"), p(r, "pair"))].append(r)

    def same_query(v: list[Record]) -> bool:
        return (len(v) == len(PLANNERS)
                and len({tuple(x["metrics"]["start"]) for x in v}) == 1
                and len({tuple(x["metrics"]["goal"]) for x in v}) == 1)  # fmt: skip

    paired = all(same_query(v) for v in groups.values())
    nest_viol = 0
    for v in groups.values():
        s = {p(x, "planner"): ok(x) for x in v}
        nest_viol += (s["rrtstar-500"] and not s["rrtstar-2000"]) or (
            s["rrtstar-2000"] and not s["rrtstar-5000"])  # fmt: skip
    astar = [r for r in recs if p(r, "planner") == "astar"]
    return {
        "records": len(recs),
        "expected": expected,
        "unique_run_ids": len(set(ids)),
        "per_planner": dict(sorted(Counter(p(r, "planner") for r in recs).items())),
        "per_size": {str(k): v for k, v in sorted(Counter(p(r, "size") for r in recs).items())},
        "outcomes": {o: sum(r["outcome"] == o for r in recs) for o in OUTCOMES},
        "unknown_outcomes": sorted({r["outcome"] for r in recs} - set(OUTCOMES)),
        "maps_used": len(maps),
        "maps_all_e1_selected": maps <= e1_maps,
        "e7_maps_used": len(maps & set(sel.get("e7_pool", []))),
        "pairs": len(groups),
        "planners_paired_on_same_query": paired,
        "budget_nesting_violations": int(nest_viol),
        "astar_all_ok_and_optimal": all(
            ok(r) and r["metrics"]["path_steps"] == r["metrics"]["bfs_steps"] for r in astar
        ),
        "timeout_s": spec["timeout_s"],
        "seed_base": spec["seed_base"],
        "records_sha256_in_metadata": meta.get("records_sha256"),
        "metadata_inputs_unchanged": meta.get("inputs_unchanged_after_run"),
    }


# ------------------------------------------------------------------ E1-maze tables
def kind_of(sel: dict[str, Any]) -> Callable[[Record], str]:
    k = {d["map"]: d["kind"] for v in sel["details"].values() for d in v}
    return lambda r: k[sel["maps_by_side"][str(p(r, "size"))][p(r, "map")]]


def outcome_table(recs: Sequence[Record]) -> list[dict[str, Any]]:
    rows = []
    for pl in PLANNERS:
        rs = [r for r in recs if p(r, "planner") == pl]
        rows.append({"planner": pl, "n": len(rs),
                     **{o: sum(r["outcome"] == o for r in rs) for o in OUTCOMES}})  # fmt: skip
    return rows


def success_table(recs: Sequence[Record], kind: Callable[[Record], str]) -> list[dict[str, Any]]:
    """Per planner × size × kind (and both kinds pooled, stratified)."""
    rows = []
    sizes = sorted({p(r, "size") for r in recs})
    for pl in PLANNERS:
        for s in sizes:
            rs = [r for r in recs if p(r, "planner") == pl and p(r, "size") == s]
            for kd in (*KINDS, "both"):
                sub = rs if kd == "both" else [r for r in rs if kind(r) == kd]
                est = cluster_rate(_clusters(sub, lambda r: p(r, "map"), kind))
                rows.append({"planner": pl, "size": s, "kind": kd, **est})
    return rows


def kind_difference(recs: Sequence[Record], kind: Callable[[Record], str],
                    *, n_boot: int = N_BOOT) -> list[dict[str, Any]]:  # fmt: skip
    """Imperfect − perfect success (pooled over sizes, strata = sizes), cluster bootstrap."""
    rows = []
    for pl in RRT:
        rs = [r for r in recs if p(r, "planner") == pl]
        ests = {}
        for kd in KINDS:
            sub = [r for r in rs if kind(r) == kd]
            ests[kd] = cluster_rate(_clusters(sub, lambda r: p(r, "map"), lambda r: p(r, "size")),
                                    n_boot=n_boot, seed=1)  # fmt: skip
        rng = np.random.default_rng(2)
        diffs = np.zeros(n_boot)
        for sign, kd in ((1, "imperfect"), (-1, "perfect")):
            sub = [r for r in rs if kind(r) == kd]
            num, den = np.zeros(n_boot), np.zeros(n_boot)
            for stratum in _clusters(sub, lambda r: p(r, "map"), lambda r: p(r, "size")):
                sc = np.array([sum(c) for c in stratum])
                nc = np.array([len(c) for c in stratum])
                pick = rng.integers(0, len(sc), size=(n_boot, len(sc)))
                num += sc[pick].sum(axis=1)
                den += nc[pick].sum(axis=1)
            diffs += sign * num / den
        lo, hi = np.quantile(diffs, [0.025, 0.975])
        rows.append({"planner": pl, "imperfect": ests["imperfect"]["rate"],
                     "perfect": ests["perfect"]["rate"],
                     "difference": ests["imperfect"]["rate"] - ests["perfect"]["rate"],
                     "low": float(lo), "high": float(hi),
                     "n_each": ests["perfect"]["n"]})  # fmt: skip
    return rows


def budget_table(recs: Sequence[Record], kind: Callable[[Record], str]) -> list[dict[str, Any]]:
    """RRT* success per budget and size (kinds pooled, stratified) plus newly solved queries."""
    rows = []
    for s in sorted({p(r, "size") for r in recs}):
        prev = 0
        for pl in RRT:
            rs = [r for r in recs if p(r, "planner") == pl and p(r, "size") == s]
            est = cluster_rate(_clusters(rs, lambda r: p(r, "map"), kind))
            rows.append({"size": s, "budget": BUDGET[pl], **est, "newly_solved": est["k"] - prev})
            prev = est["k"]
    return rows


def quality_table(recs: Sequence[Record]) -> list[dict[str, Any]]:
    """Successful RRT* paths relative to the optimal A* path of the same query (steps/BFS: A*
    is step-optimal, so its ratio is 1 by construction). Solved queries are compared with all
    queries of the cell to expose the selection effect."""
    rows = []
    for pl in RRT:
        for s in sorted({p(r, "size") for r in recs}):
            rs = [r for r in recs if p(r, "planner") == pl and p(r, "size") == s]
            win = [r for r in rs if ok(r)]
            gap = [r["metrics"]["step_gap"] for r in win]
            geo = [r["metrics"]["length"] / r["metrics"]["euclid_lower_bound"] for r in win
                   if r["metrics"]["euclid_lower_bound"] > 0]  # fmt: skip
            rows.append({
                "planner": pl, "size": s, "solved": len(win), "n": len(rs),
                "steps_over_astar_mean": float(np.mean(gap)) if gap else None,
                "steps_over_astar_median": float(np.median(gap)) if gap else None,
                "steps_over_astar_max": float(np.max(gap)) if gap else None,
                "length_over_euclid_mean": float(np.mean(geo)) if geo else None,
                "bfs_median_solved": float(np.median([r["metrics"]["bfs_steps"] for r in win]))
                if win else None,
                "bfs_median_all": float(np.median([r["metrics"]["bfs_steps"] for r in rs])),
            })  # fmt: skip
    return rows


def cost_table(recs: Sequence[Record]) -> list[dict[str, Any]]:
    rows = []
    for pl in PLANNERS:
        for s in sorted({p(r, "size") for r in recs}):
            rs = [r for r in recs if p(r, "planner") == pl and p(r, "size") == s]
            t = np.array([1e3 * r["metrics"]["time_s"] for r in rs])
            c = [r["metrics"]["counters"] for r in rs]
            row = {"planner": pl, "size": s, "n": len(rs),
                   "time_ms_median": float(np.median(t)), "time_ms_q1": float(np.quantile(t, .25)),
                   "time_ms_q3": float(np.quantile(t, .75)), "time_ms_max": float(t.max()),
                   "wall_ms_median": float(np.median([1e3 * r["wall_s"] for r in rs]))}  # fmt: skip
            if pl == "astar":
                per = [x["expansions"] / r["metrics"]["free_cells"]
                       for x, r in zip(c, rs, strict=True)]  # fmt: skip
                row["expansions_per_free_cell"] = float(np.mean(per))
            else:
                row["iterations_mean"] = float(np.mean([x["iterations"] for x in c]))
                row["tree_size_median"] = float(np.median([x["tree_size"] for x in c]))
                row["nodes_per_iteration"] = float(np.mean(
                    [x["tree_size"] / max(x["iterations"], 1) for x in c]))  # fmt: skip
            rows.append(row)
    return rows


def difficulty_table(
    recs: Sequence[Record], label: Callable[[Record], Any]
) -> list[dict[str, Any]]:
    """Query and map statistics from the A* records (one per query)."""
    g: dict[Any, list[Record]] = defaultdict(list)
    for r in recs:
        if p(r, "planner") == "astar":
            g[label(r)].append(r)
    rows = []
    for k, rs in sorted(g.items(), key=lambda kv: str(kv[0])):
        bfs = np.array([r["metrics"]["bfs_steps"] for r in rs], dtype=float)
        det = bfs / np.array([max(r["metrics"]["euclid_lower_bound"], 1e-9) for r in rs])
        free = [r["metrics"]["free_cells"] for r in rs]
        rows.append({"cell": k if isinstance(k, str) else "/".join(map(str, k)), "queries": len(rs),
                     "free_cells_median": float(np.median(free)),
                     "bfs_median": float(np.median(bfs)), "bfs_q1": float(np.quantile(bfs, .25)),
                     "bfs_q3": float(np.quantile(bfs, .75)), "detour_median": float(np.median(det)),
                     "astar_expansions_per_free_cell": float(np.mean(
                         [r["metrics"]["counters"]["expansions"] / r["metrics"]["free_cells"]
                          for r in rs]))})  # fmt: skip
    return rows


# ------------------------------------------------------------------ comparison with E1a
def _by_map(rs: Sequence[Record]) -> list[list[bool]]:
    return [[ok(r) for r in rs if p(r, "map") == m] for m in sorted({p(r, "map") for r in rs})]


def size_class_comparison(maze: Sequence[Record], e1a: Sequence[Record],
                          kind: Callable[[Record], str]) -> list[dict[str, Any]]:  # fmt: skip
    """Success at nearly equal side (31/32, 63/64, 127/128): maze kinds vs every E1a family."""
    rows = []
    for pl in PLANNERS:
        for ms, es in SIZE_PAIRS:
            for kd in KINDS:
                rs = [r for r in maze if p(r, "planner") == pl and p(r, "size") == ms
                      and kind(r) == kd]  # fmt: skip
                rows.append({"planner": pl, "side": f"{ms}/{es}", "dataset": f"maze-{kd}",
                             **cluster_rate([_by_map(rs)])})  # fmt: skip
            for fam in sorted({p(r, "family") for r in e1a}):
                rs = [r for r in e1a if p(r, "planner") == pl and p(r, "size") == es
                      and p(r, "family") == fam]  # fmt: skip
                rows.append({"planner": pl, "side": f"{ms}/{es}", "dataset": f"E1a-{fam}",
                             **cluster_rate([_by_map(rs)])})  # fmt: skip
    return rows


def bfs_bin(r: Record) -> str | None:
    d = r["metrics"]["bfs_steps"]
    for lo, hi in BFS_BINS:
        if lo <= d <= hi:
            return f"{lo}-{hi}" if hi < 10**9 else f">{lo - 1}"
    return None


def distance_comparison(maze: Sequence[Record], e1a: Sequence[Record],
                        kind: Callable[[Record], str]) -> list[dict[str, Any]]:  # fmt: skip
    """RRT* success by shortest-path (BFS) distance of the query, pooled over sizes: mazes (per
    kind) vs E1a (all families pooled, and the low-clutter 'open' family). Clusters = maps."""
    rows = []
    sets: dict[str, list[Record]] = {
        "maze-perfect": [r for r in maze if kind(r) == "perfect"],
        "maze-imperfect": [r for r in maze if kind(r) == "imperfect"],
        "E1a-all": list(e1a),
        "E1a-open": [r for r in e1a if p(r, "family") == "open"],
        "E1a-d35": [r for r in e1a if p(r, "family") == "d35"],
    }
    clus: dict[str, Callable[[Record], Any]] = {
        "maze": lambda r: (p(r, "size"), p(r, "map")),
        "E1a": lambda r: (p(r, "family"), p(r, "size"), p(r, "map")),
    }  # fmt: skip
    for pl in RRT:
        for name, rs in sets.items():
            cl = clus[name.split("-")[0]]
            for lo, hi in BFS_BINS:
                lab = f"{lo}-{hi}" if hi < 10**9 else f">{lo - 1}"
                sub = [r for r in rs if p(r, "planner") == pl and bfs_bin(r) == lab]
                est = cluster_rate(_clusters(sub, cl, lambda r: 0))
                rows.append({"planner": pl, "dataset": name, "bfs_bin": lab, **est})
    return rows


def comparability(maze_spec: dict[str, Any], e1a_spec: dict[str, Any],
                  maze_env: dict[str, Any], e1a_env: dict[str, Any]) -> dict[str, Any]:  # fmt: skip
    return {
        "planners_identical": maze_spec["planners"] == e1a_spec["planners"],
        "timeout_s": [maze_spec["timeout_s"], e1a_spec["timeout_s"]],
        "workers": [maze_spec["workers"], e1a_spec["workers"]],
        "pairs_per_map": [len(maze_spec["factors"]["pair"]), len(e1a_spec["factors"]["pair"])],
        "maps_per_cell": [len(maze_spec["factors"]["map"]), len(e1a_spec["factors"]["map"])],
        "sizes": [maze_spec["factors"]["size"], e1a_spec["factors"]["size"]],
        "seed_base": [maze_spec["seed_base"], e1a_spec["seed_base"]],
        "environment_identical": maze_env == e1a_env,
        "code_version_recorded": False,
    }


# ------------------------------------------------------------------ driver
def analyse(root: Path = Path()) -> dict[str, Any]:
    maze = load(root / MAZE / "records.jsonl")
    e1a = load(root / E1A / "records.jsonl")
    spec = json.loads((root / MAZE / "spec.json").read_text("utf-8"))
    e1a_spec = json.loads((root / E1A / "spec.json").read_text("utf-8"))
    meta = json.loads((root / MAZE / "run_metadata.json").read_text("utf-8"))
    sel = json.loads((root / SELECTION).read_text("utf-8"))
    kind = kind_of(sel)
    return {
        "verification": verify(maze, spec, sel, meta),
        "outcomes": outcome_table(maze),
        "success": success_table(maze, kind),
        "kind_difference": kind_difference(maze, kind),
        "budget": budget_table(maze, kind),
        "quality": quality_table(maze),
        "cost": cost_table(maze),
        "difficulty_maze": difficulty_table(maze, lambda r: f"maze-{kind(r)}-{p(r, 'size')}"),
        "difficulty_e1a": difficulty_table(e1a, lambda r: (p(r, "family"), p(r, "size"))),
        "e1a_outcomes": dict(Counter(r["outcome"] for r in e1a)),
        "size_class_comparison": size_class_comparison(maze, e1a, kind),
        "distance_comparison": distance_comparison(maze, e1a, kind),
        "comparability": comparability(
            spec, e1a_spec, json.loads((root / MAZE / "env.json").read_text("utf-8")),
            json.loads((root / E1A / "env.json").read_text("utf-8"))),
    }  # fmt: skip


def _f(v: Any, nd: int = 3) -> str:
    if v is None:
        return "n/a"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:.{nd}f}"
    return str(v)


def _table(rows: Sequence[dict[str, Any]], cols: Sequence[str], nd: int = 3) -> list[str]:
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join(_f(r.get(c), nd) for c in cols) + " |" for r in rows]
    return out


def _rate(r: dict[str, Any]) -> str:
    if r["rate"] is None:
        return "n/a (0 queries)"
    return f"{r['k']}/{r['n']} = {r['rate']:.2f} [{r['low']:.2f}, {r['high']:.2f}]"


def render(a: dict[str, Any]) -> str:
    v = a["verification"]
    lines = ["# E1-maze results (generated by `robocoord.experiments.e1_maze_analysis`)", "",
         "Source of truth: `results/experiments/e1_maze/records.jsonl` (raw, unchanged). Outcomes: "
         "`ok` = path found; `budget_exhausted` = RRT* completed its iteration budget without a "
         "path (a planner result, not an error or timeout); `timeout` = 30 s cap; `error` = "
         "exception. Intervals: 95 % cluster bootstrap over mazes (the 20 queries of a maze are "
         "clustered), stratified by maze kind when kinds are pooled; 5 mazes per kind and size, "
         "so intervals are coarse and describe these mazes only.", "",
         "## 1. Verification", ""]  # fmt: skip
    lines += [f"- {k}: {_f(val)}" for k, val in v.items()]
    lines += ["", "## 2. Outcomes by planner", "",
          *_table(a["outcomes"], ["planner", "n", *OUTCOMES]),
          "", "## 3. Success rate by maze size and kind", "",
          "Cell = successes/queries = rate [95 % CI]; each kind cell = 5 mazes × 20 queries; "
          "'both' = 10 mazes, stratified.", ""]  # fmt: skip
    sizes = sorted({r["size"] for r in a["success"]})
    lines += [
        "| planner | kind | " + " | ".join(f"side {s}" for s in sizes) + " |",
        "|" + "---|" * (2 + len(sizes)),
    ]
    for pl in PLANNERS:
        for kd in (*KINDS, "both"):
            cells = [next(r for r in a["success"] if r["planner"] == pl and r["size"] == s
                          and r["kind"] == kd) for s in sizes]  # fmt: skip
            lines.append(f"| {pl} | {kd} | " + " | ".join(_rate(c) for c in cells) + " |")
    lines += ["", "### 3b. Imperfect − perfect (RRT*, pooled over sizes; strata = sizes; 25 mazes "
          "and 500 queries per kind)", "",
          *_table(a["kind_difference"], ["planner", "n_each", "imperfect", "perfect",
                                         "difference", "low", "high"]),
          "", "## 4. RRT* success across iteration budgets (kinds pooled, stratified)", "",
          "Budgets are nested on every query (a query solved at a smaller budget is solved at "
          "every larger one; violations: "
          f"{v['budget_nesting_violations']}), so 'newly_solved' counts the queries first "
          "solved at that budget.", "",
          *_table(a["budget"], ["size", "budget", "k", "n", "rate", "low", "high",
                                "newly_solved"]),
          "", "## 5. Path quality of successful RRT* runs relative to the optimal A* path", "",
          "steps_over_astar = executed (4-connected) RRT* steps / A* steps on the same query "
          "(A* = 1 by construction). length_over_euclid = continuous reference-curve length / "
          "straight-line bound. Only solved queries enter; `bfs_median_solved` vs `bfs_median_all` "
          "shows that solved queries are the short ones (selection effect).", "",
          *_table(a["quality"], ["planner", "size", "solved", "n", "steps_over_astar_mean",
                                 "steps_over_astar_median", "steps_over_astar_max",
                                 "length_over_euclid_mean", "bfs_median_solved",
                                 "bfs_median_all"]),
          "", "## 6. Runtime and computational cost", "",
          "Planner time (`time_s`) per query, measured with 10 concurrent worker processes "
          "(as E1a). A*: expansions per free cell. RRT*: iterations, final tree size and nodes "
          "added per iteration (iterations whose steer segment is blocked add none).", "",
          *_table(a["cost"], ["planner", "size", "n", "time_ms_median", "time_ms_q1",
                              "time_ms_q3", "time_ms_max", "wall_ms_median",
                              "expansions_per_free_cell", "iterations_mean", "tree_size_median",
                              "nodes_per_iteration"]),
          "", "## 7. Query difficulty (from the A* records)", "",
          "detour = BFS steps / straight-line distance between start and goal.", "",
          *_table(a["difficulty_maze"], ["cell", "queries", "free_cells_median", "bfs_median",
                                         "bfs_q1", "bfs_q3", "detour_median",
                                         "astar_expansions_per_free_cell"]),
          "", "E1a (`e1a_planners_static_r3`) for reference:", "",
          *_table(a["difficulty_e1a"], ["cell", "queries", "free_cells_median", "bfs_median",
                                        "detour_median", "astar_expansions_per_free_cell"]),
          "", "## 8. Comparison with E1a (descriptive; no cross-dataset test)", "",
          "Comparability: " + ", ".join(f"{k} = {_f(val)}" for k, val in
                                        a["comparability"].items()),
          "", "### 8a. Success at nearly equal side (maze 2d + 1 vs E1a side)", "",
          *[f"- {r['planner']} · side {r['side']} · {r['dataset']}: {_rate(r)}"
            for r in a["size_class_comparison"] if r["planner"] != "astar"],
          "", "### 8b. RRT* success by query distance (BFS steps), sizes pooled", "",
          "Conditions on how far apart start and goal are, the main confounder between the two "
          "datasets (maze queries are 2–4× longer than the straight line).", "",
          *_table(a["distance_comparison"], ["planner", "dataset", "bfs_bin", "k", "n", "rate",
                                             "low", "high", "clusters"])]  # fmt: skip
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="E1-maze analysis (reads records only)")
    ap.add_argument("--out", type=Path, default=MAZE / "analysis")
    a = ap.parse_args(argv)
    res = analyse()
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "analysis.json").write_text(json.dumps(res, indent=1, default=str) + "\n", "utf-8")
    (a.out / "tables.md").write_text(render(res), "utf-8")
    print(json.dumps(res["verification"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
