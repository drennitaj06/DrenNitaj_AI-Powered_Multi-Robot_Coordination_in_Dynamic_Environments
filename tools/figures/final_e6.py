"""E6 figures (scalability), computed from the E6 analysis output only (which reads the records).

Inputs (read only): ``results/final/e6/analysis/analysis.json`` (``final_analysis_e6``) and, for
``SOURCES.md``, the records file. Output: SVG + CSV per figure and ``SOURCES.md``.

Usage (from the repository root)::

    python tools/figures/final_e6.py --out results/final/e6/figures

Intervals: 95 % percentile bootstrap over each cell's 20 test seeds (from the analysis).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))
from svgplot import AXIS, NEUTRAL, SERIES, Axes, Figure

from robocoord.experiments.final_tasks import e6_cells

CTRL = {"baseline": ("Baseline", NEUTRAL[0], "square"), "madql-hist-s2": ("MADQL", SERIES[0], "circle"),
        "mappo-v5-s3": ("MAPPO", SERIES[1], "circle"), "ippo-v5-s3": ("IPPO", SERIES[2], "circle")}  # fmt: skip
SIZE_COLOUR = {16: SERIES[3], 32: SERIES[6], 64: SERIES[4]}


def ylo(rows: Sequence[dict[str, Any]]) -> float:
    """Lower completion-axis limit: the lowest CI bound, floored to 0.1 (at most 0.9)."""
    lows = [r["completion_low"] for r in rows if r.get("completion_low") is not None
            and not math.isnan(r["completion_low"])]  # fmt: skip
    return min(0.9, math.floor(10 * min(lows, default=0.0)) / 10)


def cell_of(rows: Sequence[dict[str, Any]], **f: Any) -> dict[str, dict[str, Any]]:
    cells = e6_cells()
    keep = {k for k, c in cells.items() if all(c[a] == v for a, v in f.items())}
    return {r["cell"]: r for r in rows if r["cell"] in keep}


def _series(rows: Sequence[dict[str, Any]], ctrl: str, planner: str, x: str,
            **fixed: Any) -> list[tuple[float, dict[str, Any]]]:  # fmt: skip
    cells = e6_cells()
    pts = [(float(cells[r["cell"]][x]), r) for r in rows
           if r["controller"] == ctrl and r["planner"] == planner
           and all(cells[r["cell"]][a] == v for a, v in fixed.items())
           and r["completion"] is not None]  # fmt: skip
    return sorted(pts, key=lambda p: p[0])


def fig_n_sweep(rows: Sequence[dict[str, Any]], scal: Sequence[dict[str, Any]]) -> str:
    fig = Figure(920, 440, "E6: scaling with the number of robots (32×32, 15 % walls, 2 tasks per robot)",
                 "K = 8 dynamic obstacles (4 random walks, 4 patrols), T = 400 steps; learned "
                 "controllers with R+S+D. Solid = A*, dashed = RRT*. Lines: 95 % bootstrap "
                 "intervals over 20 test seeds.")  # fmt: skip
    fig.legend = [(name, col, shape) for name, col, shape in CTRL.values()]
    fig.legend += [
        ("A*", NEUTRAL[0], "line"),
        ("RRT*", NEUTRAL[0], "dash"),
        ("100 ms/step reference", AXIS, "dash"),
    ]
    xt = [2, 4, 8, 16, 32]
    walls = [r["wall_ms_high"] for r in rows if r.get("wall_ms_high") is not None
             and not math.isnan(r["wall_ms_high"])]  # fmt: skip
    wlo = min(r["wall_ms_low"] for r in rows if r.get("wall_ms_low") and r["wall_ms_low"] > 0)
    ax1 = fig.add(Axes(90, 130, 340, 240, xlim=(1.7, 38), xlog=True, ylim=(ylo(rows), 1.0),
                       xticks=xt, xticklabels=[str(v) for v in xt], xlabel="robots N",
                       title="Completion (delivered / released)"))  # fmt: skip
    ax2 = fig.add(Axes(540, 130, 340, 240, xlim=(1.7, 38), xlog=True, ylog=True,
                       ylim=(10 ** math.floor(math.log10(wlo)), 10 ** math.ceil(math.log10(max(walls)))),
                       xticks=xt, xticklabels=[str(v) for v in xt], xlabel="robots N",
                       title="Wall time per step (ms, log scale)"))  # fmt: skip
    for ctrl, (name, col, shape) in CTRL.items():
        for pl, dash in (("astar", None), ("rrtstar", "5 4")):
            pts = _series(rows, ctrl, pl, "robots", size=32, density=0.15, tasks_per_robot=2)
            if not pts:
                continue
            xs = [p[0] for p in pts]
            ax1.line(xs, [p[1]["completion"] for p in pts], col, dash=dash)
            ax2.line(xs, [p[1]["wall_ms_per_step"] for p in pts], col, dash=dash)
            for x, r in pts:
                tip = f"{name}, {pl}, N = {int(x)}"
                ax1.vrange(x, r["completion_low"], r["completion_high"], col, width=1.5)
                ax1.point(x, r["completion"], col, shape=shape, hollow=pl == "rrtstar", r=3.5,
                          title=f"{tip}: {r['completion']:.3f} [{r['completion_low']:.3f}, "
                          f"{r['completion_high']:.3f}]; truncated {r['truncated']}/{r['ok']}")  # fmt: skip
                ax2.point(x, r["wall_ms_per_step"], col, shape=shape, hollow=pl == "rrtstar", r=3.5,
                          title=f"{tip}: {r['wall_ms_per_step']:.2f} ms/step")  # fmt: skip
    ax2.hline(100.0, AXIS)
    expo = "; ".join(f"{CTRL[s['controller']][0]} {'A*' if s['planner'] == 'astar' else 'RRT*'} "
                     f"{s['exponent']:.2f} [{s['low']:.2f}, {s['high']:.2f}]" for s in scal)  # fmt: skip
    fig.notes = ["Completion = Σ delivered / Σ released; episodes that reach T = 400 count with "
                 "their undelivered tasks. RRT* runs only on this sweep. Wall time per step "
                 "(planning, allocation and controller inference) is measured in one "
                 "single-threaded worker process, 10 running concurrently, with other "
                 "applications open: times under concurrent load, not the isolated "
                 "single-process NFR-PERF-2 benchmark.",
                 "Log–log exponent of wall time per step over N = 2–32 (95 % CI resampling the "
                 f"20 seeds within each N): {expo}. Descriptive only: separate intervals are not "
                 "paired tests."]  # fmt: skip
    return fig.svg()


def fig_size_by_n(rows: Sequence[dict[str, Any]]) -> str:
    fig = Figure(920, 440, "E6: completion by robots and map size (A*, 15 % walls, 2 tasks per robot)",
                 "Fixed K = 8 obstacles, so obstacle density per free cell falls about 16-fold from "
                 "16×16 to 64×64 (tables.md). Lines: 95 % bootstrap intervals over 20 test seeds.")  # fmt: skip
    fig.legend = [(f"{s}×{s}", c, "line") for s, c in SIZE_COLOUR.items()]
    xt = [4, 8, 16, 32]
    w, gap = 190, 32
    for i, (ctrl, (name, _col, _shape)) in enumerate(CTRL.items()):
        ax = fig.add(Axes(70 + i * (w + gap), 130, w, 230, xlim=(3.4, 38), xlog=True,
                          ylim=(ylo(rows), 1.0), xticks=xt, xticklabels=[str(v) for v in xt],
                          xlabel="robots N", title=name))  # fmt: skip
        for size, col in SIZE_COLOUR.items():
            pts = [p for p in _series(rows, ctrl, "astar", "robots", size=size, density=0.15,
                                      tasks_per_robot=2) if p[0] >= 4]  # fmt: skip
            if not pts:
                continue
            ax.line([p[0] for p in pts], [p[1]["completion"] for p in pts], col)
            for x, r in pts:
                ax.vrange(x, r["completion_low"], r["completion_high"], col, width=1.5)
                ax.point(x, r["completion"], col, r=3.2,
                         title=f"{name}, {size}×{size}, N = {int(x)}: {r['completion']:.3f} "
                         f"[{r['completion_low']:.3f}, {r['completion_high']:.3f}]; truncated "
                         f"{r['truncated']}/{r['ok']}")  # fmt: skip
    fig.notes = ["N = 2 is measured on 32×32 only and is shown in the robots figure. "
                 "Descriptive only: separate intervals are not paired tests, and an interval of "
                 "[1, 1] (all 20 seeds complete) does not establish certainty."]  # fmt: skip
    return fig.svg()


def fig_factors(rows: Sequence[dict[str, Any]]) -> str:
    fig = Figure(920, 400, "E6: tasks per robot and wall density at the centre (N = 8, 32×32, A*)",
                 "Completion with 95 % bootstrap intervals over 20 test seeds.")  # fmt: skip
    fig.legend = [(name, col, shape) for name, col, shape in CTRL.values()]
    panels = (("tasks_per_robot", [1, 2, 4], {"size": 32, "density": 0.15}, "tasks per robot"),
              ("density", [0.0, 0.15, 0.3], {"size": 32, "tasks_per_robot": 2}, "wall density"))  # fmt: skip
    for j, (factor, levels, fixed, label) in enumerate(panels):
        cats = [f"{v:g}" for v in levels]
        ax = fig.add(Axes(90 + j * 440, 120, 360, 220, xcats=cats, ylim=(ylo(rows), 1.0),
                          xlabel=label, title=f"Completion by {label}"))  # fmt: skip
        for k, (ctrl, (name, col, shape)) in enumerate(CTRL.items()):
            pts = _series(rows, ctrl, "astar", factor, robots=8, **fixed)
            off = (k - 1.5) * 0.12
            for x, r in pts:
                i = levels.index(x)
                ax.vrange(i + off, r["completion_low"], r["completion_high"], col, width=1.5)
                ax.point(i + off, r["completion"], col, shape=shape, r=3.5,
                         title=f"{name}, {label} {x:g}: {r['completion']:.3f} "
                         f"[{r['completion_low']:.3f}, {r['completion_high']:.3f}]")  # fmt: skip
    return fig.svg()


def write_csv(path: Path, rows: Sequence[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="E6 figures (read only)")
    ap.add_argument(
        "--analysis", type=Path, default=Path("results/final/e6/analysis/analysis.json")
    )
    ap.add_argument("--records", type=Path, default=Path("results/final/e6/records.jsonl"))
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    res = json.loads(a.analysis.read_text("utf-8"))
    rows = res["outcomes"]
    a.out.mkdir(parents=True, exist_ok=True)
    write_csv(a.out / "e6_outcomes.csv", rows)
    scal = res["scaling"]
    write_csv(a.out / "e6_scaling.csv",
              [{k: (" ".join(f"{v:g}" for v in val) if isinstance(val, list) else val)
                for k, val in s.items()} for s in scal])  # fmt: skip
    (a.out / "e6_n_sweep.svg").write_text(fig_n_sweep(rows, scal), "utf-8")
    (a.out / "e6_size_by_n.svg").write_text(fig_size_by_n(rows), "utf-8")
    (a.out / "e6_factors.svg").write_text(fig_factors(rows), "utf-8")
    src = [f"- `{p.as_posix()}` sha256 `{hashlib.sha256(p.read_bytes()).hexdigest()}`"
           for p in (a.records, a.analysis) if p.is_file()]  # fmt: skip
    (a.out / "SOURCES.md").write_text(
        "# E6 figure sources\n\nGenerated by `tools/figures/final_e6.py` (reads only).\n\n"
        + "\n".join(src) + "\n", "utf-8")  # fmt: skip
    print("wrote", sorted(p.name for p in a.out.iterdir()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
