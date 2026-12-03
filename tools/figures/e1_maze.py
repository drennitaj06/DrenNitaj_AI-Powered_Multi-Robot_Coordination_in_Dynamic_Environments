"""E1-maze figures (Issue #7), computed from the E1-maze analysis output and the raw records.

Inputs (read only): ``results/experiments/e1_maze/analysis/analysis.json`` (from
``python -m robocoord.experiments.e1_maze_analysis``) and, for the path-quality figure,
``results/experiments/e1_maze/records.jsonl``. Output: SVG + CSV per figure and ``SOURCES.md``.

Usage (from the repository root)::

    python -m robocoord.experiments.e1_maze_analysis
    python tools/figures/e1_maze.py --out results/experiments/e1_maze/figures

Intervals: 95 % cluster bootstrap over mazes (E1a: over maps), from the analysis.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from svgplot import NEUTRAL, SERIES, Axes, Figure

PLANNERS = ("astar", "rrtstar-500", "rrtstar-2000", "rrtstar-5000")
NAME = {"astar": "A*", "rrtstar-500": "RRT* 500", "rrtstar-2000": "RRT* 2 000",
        "rrtstar-5000": "RRT* 5 000"}  # fmt: skip
COL = {"astar": NEUTRAL[0], "rrtstar-500": SERIES[3], "rrtstar-2000": SERIES[1],
       "rrtstar-5000": SERIES[0]}  # fmt: skip
SIDES = (21, 31, 63, 127, 201)
SIDE_COL = dict(zip(SIDES, (SERIES[2], SERIES[0], SERIES[6], SERIES[1], SERIES[4]), strict=True))
DATASETS = {"maze-perfect": (SERIES[0], "circle", "Maze, perfect"),
            "maze-imperfect": (SERIES[1], "circle", "Maze, imperfect"),
            "E1a-all": (NEUTRAL[0], "square", "E1a, all 7 families"),
            "E1a-open": (NEUTRAL[1], "triangle", "E1a, open"),
            "E1a-d35": (NEUTRAL[2], "diamond", "E1a, 35 % density")}  # fmt: skip


def _rows(a: dict[str, Any], key: str, **f: Any) -> list[dict[str, Any]]:
    return [r for r in a[key] if all(r.get(k) == v for k, v in f.items())]


def fig_success(a: dict[str, Any]) -> str:
    fig = Figure(920, 430, "E1-maze: success rate versus maze size",
                 "Share of the 100 queries per cell (5 mazes × 20 start–goal pairs) solved within "
                 "the budget; lines are 95 % cluster-bootstrap intervals over mazes. A* solves "
                 "every query.")  # fmt: skip
    fig.legend = [(NAME[pl], COL[pl], "circle") for pl in PLANNERS]
    for j, kd in enumerate(("perfect", "imperfect")):
        ax = fig.add(Axes(90 + j * 440, 130, 360, 230, xlim=(18, 240), xlog=True, ylim=(0, 1),
                          xticks=SIDES, xticklabels=[str(s) for s in SIDES],
                          xlabel="maze side (cells)", ylabel="success rate" if j == 0 else "",
                          title=f"{kd.capitalize()} mazes"))  # fmt: skip
        for i, pl in enumerate(PLANNERS):
            pts = sorted((r["size"], r) for r in _rows(a, "success", planner=pl, kind=kd))
            xs = [s * (1 + 0.03 * (i - 1.5)) for s, _ in pts]
            ax.line(xs, [r["rate"] for _, r in pts], COL[pl])
            for x, (s, r) in zip(xs, pts, strict=True):
                ax.vrange(x, r["low"], r["high"], COL[pl], width=1.5)
                ax.point(x, r["rate"], COL[pl], r=3.5,
                         title=f"{NAME[pl]}, {kd}, side {s}: {r['k']}/{r['n']} "
                         f"[{r['low']:.2f}, {r['high']:.2f}]")  # fmt: skip
    fig.notes = ["RRT* outcomes other than success are 'budget_exhausted' (the full iteration "
                 "budget ran without a path); there were no timeouts or errors. Points are offset "
                 "slightly so that intervals do not overlap."]  # fmt: skip
    return fig.svg()


def fig_budget(a: dict[str, Any]) -> str:
    fig = Figure(640, 430, "E1-maze: RRT* success versus iteration budget",
                 "Perfect and imperfect mazes pooled (stratified); 200 queries (10 mazes) per "
                 "point; 95 % cluster-bootstrap intervals.")  # fmt: skip
    fig.legend = [(f"side {s}", SIDE_COL[s], "circle") for s in SIDES]
    ax = fig.add(Axes(90, 130, 500, 230, xlim=(400, 6500), xlog=True, ylim=(0, 1),
                      xticks=(500, 2000, 5000), xticklabels=("500", "2 000", "5 000"),
                      xlabel="RRT* iteration budget", ylabel="success rate"))  # fmt: skip
    for i, s in enumerate(SIDES):
        pts = sorted((r["budget"], r) for r in _rows(a, "budget", size=s))
        xs = [b * (1 + 0.025 * (i - 2)) for b, _ in pts]
        ax.line(xs, [r["rate"] for _, r in pts], SIDE_COL[s])
        for x, (b, r) in zip(xs, pts, strict=True):
            ax.vrange(x, r["low"], r["high"], SIDE_COL[s], width=1.5)
            ax.point(x, r["rate"], SIDE_COL[s], r=3.5,
                     title=f"side {s}, budget {b}: {r['k']}/{r['n']} "
                     f"[{r['low']:.2f}, {r['high']:.2f}]")  # fmt: skip
    fig.notes = ["Budgets are nested on every query (0 violations): more iterations only add "
                 "solved queries. Above side 31 the budget barely matters."]  # fmt: skip
    return fig.svg()


def fig_distance(a: dict[str, Any]) -> str:
    bins = [r["bfs_bin"] for r in _rows(a, "distance_comparison", planner="rrtstar-5000",
                                        dataset="E1a-all")]  # fmt: skip
    fig = Figure(920, 440, "RRT* success by query distance: mazes versus E1a maps",
                 "Success within the budget by shortest-path (BFS) distance between start and "
                 "goal, sizes pooled; 95 % cluster-bootstrap intervals over mazes / maps. Bins "
                 "with fewer than 10 queries are omitted. Descriptive; no cross-dataset test.")  # fmt: skip
    fig.legend = [(lab, col, shp) for col, shp, lab in DATASETS.values()]
    for j, pl in enumerate(("rrtstar-500", "rrtstar-5000")):
        ax = fig.add(Axes(90 + j * 440, 140, 360, 230, xcats=bins, ylim=(0, 1),
                          xlabel="BFS distance (grid steps)",
                          ylabel="success rate" if j == 0 else "",
                          title=NAME[pl]))  # fmt: skip
        for k, (ds, (col, shp, lab)) in enumerate(DATASETS.items()):
            off = (k - 2) * 0.12
            pts = [(bins.index(r["bfs_bin"]), r) for r in
                   _rows(a, "distance_comparison", planner=pl, dataset=ds) if r["n"] >= 10]  # fmt: skip
            if not pts:
                continue
            ax.line([i + off for i, _ in pts], [r["rate"] for _, r in pts], col, width=1.5)
            for i, r in pts:
                ax.vrange(i + off, r["low"], r["high"], col, width=1.5)
                ax.point(i + off, r["rate"], col, shape=shp, r=3.5,
                         title=f"{lab}, {NAME[pl]}, BFS {r['bfs_bin']}: {r['k']}/{r['n']} "
                         f"[{r['low']:.2f}, {r['high']:.2f}]")  # fmt: skip
    fig.notes = ["Maze queries are long: median BFS distance 20–163 steps in imperfect and "
                 "53–2 479 in perfect mazes (E1a 11–118). Conditioning on distance removes most "
                 "of that difference; at equal distance maze success is still lower."]  # fmt: skip
    return fig.svg()


def fig_cost(a: dict[str, Any]) -> str:
    fig = Figure(920, 430, "E1-maze: planner time and search effort versus maze size",
                 "Median planner time per query with interquartile range (left; log scale), "
                 "measured with 10 concurrent worker processes, and A* expansions per free cell "
                 "(right).")  # fmt: skip
    fig.legend = [(NAME[pl], COL[pl], "circle") for pl in PLANNERS]
    cost = a["cost"]
    lo = min(r["time_ms_q1"] for r in cost)
    hi = max(r["time_ms_q3"] for r in cost)
    ax = fig.add(Axes(90, 130, 360, 230, xlim=(18, 240), xlog=True, ylim=(10 ** np.floor(np.log10(lo)), 10 ** np.ceil(np.log10(hi))),
                      ylog=True, xticks=SIDES, xticklabels=[str(s) for s in SIDES],
                      xlabel="maze side (cells)", ylabel="planner time (ms)"))  # fmt: skip
    for pl in PLANNERS:
        pts = sorted((r["size"], r) for r in cost if r["planner"] == pl)
        ax.line([s for s, _ in pts], [r["time_ms_median"] for _, r in pts], COL[pl])
        for s, r in pts:
            ax.vrange(s, r["time_ms_q1"], r["time_ms_q3"], COL[pl], width=1.5)
            ax.point(s, r["time_ms_median"], COL[pl], r=3.5,
                     title=f"{NAME[pl]}, side {s}: median {r['time_ms_median']:.2f} ms")  # fmt: skip
    diff = {(r["cell"]): r for r in a["difficulty_maze"]}
    ax2 = fig.add(Axes(550, 130, 340, 230, xlim=(18, 240), xlog=True, ylim=(0, 0.6),
                       xticks=SIDES, xticklabels=[str(s) for s in SIDES],
                       xlabel="maze side (cells)", ylabel="A* expansions / free cell"))  # fmt: skip
    for kd, col in (("perfect", SERIES[0]), ("imperfect", SERIES[1])):
        pts = [(s, diff[f"maze-{kd}-{s}"]["astar_expansions_per_free_cell"]) for s in SIDES]
        ax2.line([s for s, _ in pts], [v for _, v in pts], col)
        for s, v in pts:
            ax2.point(s, v, col, r=3.5, title=f"{kd}, side {s}: {v:.3f}")
    e1a = [r for r in a["difficulty_e1a"] if r["cell"].endswith(("/32", "/64", "/128"))]
    for r in e1a:
        s = int(r["cell"].split("/")[1])
        ax2.point(s, r["astar_expansions_per_free_cell"], NEUTRAL[2], shape="square", r=2.5,
                  title=f"E1a {r['cell']}: {r['astar_expansions_per_free_cell']:.3f}")  # fmt: skip
    fig.notes = ["Right panel: blue = perfect mazes, orange = imperfect mazes, grey squares = "
                 "E1a families at sides 32/64/128. RRT* time per query is dominated by the "
                 "iteration budget, which it always uses fully (it keeps refining after a first "
                 "solution); in mazes most iterations add no node, so it is cheaper per run than "
                 "on E1a maps (E1a medians up to several seconds at 5 000 iterations)."]  # fmt: skip
    return fig.svg()


def fig_quality(records: Sequence[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    pts = [(r["params"]["planner"], r["params"]["size"], r["metrics"]["step_gap"],
            r["metrics"]["bfs_steps"]) for r in records
           if r["outcome"] == "ok" and r["params"]["planner"] != "astar"]  # fmt: skip
    rows = [
        {"planner": pl, "size": s, "steps_over_astar": g, "bfs_steps": b} for pl, s, g, b in pts
    ]
    fig = Figure(640, 430, "E1-maze: path quality of successful RRT* runs",
                 "Executed (4-connected) RRT* path steps divided by the optimal A* steps on the "
                 "same query; every successful RRT* run, by budget. 1.0 = as short as A*.")  # fmt: skip
    fig.legend = [(f"side {s}", SIDE_COL[s], "circle") for s in SIDES]
    cats = [NAME[pl] for pl in ("rrtstar-500", "rrtstar-2000", "rrtstar-5000")]
    top = max(2.4, max((g for _, _, g, _ in pts), default=1.0) * 1.05)
    ax = fig.add(Axes(90, 130, 500, 230, xcats=cats, ylim=(0.95, top),
                      ylabel="RRT* steps / A* steps"))  # fmt: skip
    rng = np.random.default_rng(0)
    for pl, s, g, b in pts:
        i = ("rrtstar-500", "rrtstar-2000", "rrtstar-5000").index(pl)
        ax.point(i + float(rng.uniform(-0.3, 0.3)), g, SIDE_COL[s], r=2.6,
                 title=f"{NAME[pl]}, side {s}, BFS {b}: {g:.3f}")  # fmt: skip
    ax.hline(1.0, NEUTRAL[1])
    n = {c: sum(1 for p_, *_ in pts if NAME[p_] == c) for c in cats}
    fig.notes = [f"Solved runs: {', '.join(f'{c} {k}' for c, k in n.items())}. Solved queries "
                 "are the short ones (median BFS 6–22 steps), so these ratios describe easy "
                 "queries only (selection effect)."]  # fmt: skip
    return fig.svg(), rows


def write_csv(path: Path, rows: Sequence[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        fields = list(dict.fromkeys(k for r in rows for k in r))  # union, first-seen order
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="E1-maze figures (read only)")
    ap.add_argument("--analysis", type=Path,
                    default=Path("results/experiments/e1_maze/analysis/analysis.json"))  # fmt: skip
    ap.add_argument("--records", type=Path,
                    default=Path("results/experiments/e1_maze/records.jsonl"))  # fmt: skip
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    res = json.loads(a.analysis.read_text("utf-8"))
    recs = [json.loads(x) for x in a.records.read_text("utf-8").splitlines() if x.strip()]
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "e1_maze_success_by_size.svg").write_text(fig_success(res), "utf-8")
    write_csv(a.out / "e1_maze_success_by_size.csv", res["success"])
    (a.out / "e1_maze_budget.svg").write_text(fig_budget(res), "utf-8")
    write_csv(a.out / "e1_maze_budget.csv", res["budget"])
    (a.out / "e1_maze_vs_e1a_distance.svg").write_text(fig_distance(res), "utf-8")
    write_csv(a.out / "e1_maze_vs_e1a_distance.csv", res["distance_comparison"])
    (a.out / "e1_maze_cost.svg").write_text(fig_cost(res), "utf-8")
    write_csv(a.out / "e1_maze_cost.csv", res["cost"])
    svg, rows = fig_quality(recs)
    (a.out / "e1_maze_path_quality.svg").write_text(svg, "utf-8")
    write_csv(a.out / "e1_maze_path_quality.csv", rows)
    src = [f"- `{p.as_posix()}` sha256 `{hashlib.sha256(p.read_bytes()).hexdigest()}`"
           for p in (a.records, a.analysis)]  # fmt: skip
    (a.out / "SOURCES.md").write_text(
        "# E1-maze figure sources\n\nGenerated by `tools/figures/e1_maze.py` (reads only) after "
        "`python -m robocoord.experiments.e1_maze_analysis`.\n\n" + "\n".join(src) + "\n",
        "utf-8")  # fmt: skip
    print("wrote", sorted(p.name for p in a.out.iterdir()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
