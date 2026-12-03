"""Task lists of the final evaluation (protocol ``docs/research/2026-11-30-issue-7-8-evaluation-
protocol.md``, revision 3; approved arms A1–A6, A8).

Builds :class:`~robocoord.marl.evaluation.EvalTask` lists only; running them is
:mod:`robocoord.experiments.final_eval`. Counts are asserted by tests against protocol §3:

* **E5** (seeds 20 500–20 549): OFF rule-based 1 200; OFF learned 9 policies × 600 = 5 400;
  RSD (A\\* only) 2 700; shield ablation, predictive arm 450 (the off arm is the E5-OFF cells
  full / A\\* / auction, not re-run). 9 750 tasks.
* **E6** (seeds 20 400–20 419): 17 A\\* cells × 4 controllers × 20 + 5 RRT\\* N-sweep cells ×
  4 × 20 = 1 760; learned controllers in R + S + D.
* **E7** (seeds 20 300–20 349): built in :mod:`robocoord.experiments.e7` (Revision 4, A13).

R + S + D = ``supervisor="R+S"`` with ``deadlock=True`` (the Phase 6 RSD arm).
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from robocoord.marl.evaluation import EvalTask
from robocoord.marl.scenarios import LEVELS, ScenarioDist

from .final_eval import TEST_BLOCKS, spec_sha256

__all__ = ["e5_tasks", "e6_dists", "e6_tasks", "policies", "spec_sha256", "summary"]

TRAINING = Path("results/training")
V5_SELECTIONS = Path("results/dev6a/l1_selection/frozen/selections.json")
PLANNERS = ("astar", "rrtstar")
ALLOCATORS = ("auction", "sequential")
DYNAMICS = tuple(LEVELS)  # ("static", "obstacles", "full")
RSD = {"supervisor": "R+S", "deadlock": True}


# ------------------------------------------------------------------ policies (protocol §2)
def policies(root: Path = Path()) -> dict[str, list[tuple[str, str, str]]]:
    """``{family: [(label, controller, checkpoint path), …]}`` for seeds 1–3."""
    sel = json.loads((root / V5_SELECTIONS).read_text("utf-8"))["runs"]
    out: dict[str, list[tuple[str, str, str]]] = {"madql": [], "mappo": [], "ippo": []}
    for s in (1, 2, 3):
        out["madql"].append((f"madql-hist-s{s}", "madql",
                             str(TRAINING / f"madql_seed{s}" / "best.pt")))  # fmt: skip
        for fam in ("mappo", "ippo"):
            run = f"{fam}_seed{s}"
            ck = TRAINING / run / "checkpoints" / sel[run]["selected"]
            out[fam].append((f"{fam}-v5-s{s}", "ppo", str(ck)))
    return out


#: Median-validation policies (protocol §2): MADQL seed 2, MAPPO seed 3, IPPO seed 3.
MEDIAN_SEED = {"madql": 2, "mappo": 3, "ippo": 3}


def _learned(root: Path) -> list[tuple[str, str, str]]:
    p = policies(root)
    return [*p["madql"], *p["mappo"], *p["ippo"]]


# ------------------------------------------------------------------ E5
def e5_tasks(root: Path = Path()) -> dict[str, list[EvalTask]]:
    seeds = list(TEST_BLOCKS["E5"])
    arms: dict[str, list[EvalTask]] = {"off-rule": [], "off-learned": [], "rsd": [], "shield": []}
    grid = [
        (pl, al, lv, s) for pl in PLANNERS for al in ALLOCATORS for lv in DYNAMICS for s in seeds
    ]
    for ctrl in ("baseline", "reference"):
        arms["off-rule"] += [EvalTask(ctrl, lv, s, planner=pl, allocator=al, block="E5",
                                      label=ctrl) for pl, al, lv, s in grid]  # fmt: skip
    for label, ctrl, ck in _learned(root):
        arms["off-learned"] += [EvalTask(ctrl, lv, s, planner=pl, allocator=al, block="E5",
                                         checkpoint=ck, label=label)
                                for pl, al, lv, s in grid]  # fmt: skip
        arms["rsd"] += [EvalTask(ctrl, lv, s, planner="astar", allocator=al, block="E5",
                                 checkpoint=ck, label=label, **RSD)  # type: ignore[arg-type]
                        for al in ALLOCATORS for lv in DYNAMICS for s in seeds]  # fmt: skip
        arms["shield"] += [EvalTask(ctrl, "full", s, planner="astar", allocator="auction",
                                    block="E5", checkpoint=ck, label=label, shield="predictive")
                           for s in seeds]  # fmt: skip
    return arms


# ------------------------------------------------------------------ E6
E6_CENTRE = {"robots": 8, "tasks_per_robot": 2, "size": 32, "density": 0.15}
E6_OBSTACLES = 8  # "moving obstacles" (05 §B.4); the centre's K of the evaluation levels
E6_MAX_STEPS = 400


def _cell_key(c: dict[str, Any]) -> str:
    return f"e6:N{c['robots']}-T{c['tasks_per_robot']}-S{c['size']}-D{round(c['density'] * 100)}"


def e6_cells() -> dict[str, dict[str, Any]]:
    """17 distinct cells: one factor at a time (11) plus the N × size grid (6 new)."""
    cells: list[dict[str, Any]] = [dict(E6_CENTRE)]
    for f, values in (("robots", (2, 4, 16, 32)), ("tasks_per_robot", (1, 4)),
                      ("size", (16, 64)), ("density", (0.0, 0.30))):  # fmt: skip
        cells += [{**E6_CENTRE, f: v} for v in values]
    cells += [{**E6_CENTRE, "robots": n, "size": z} for n in (4, 16, 32) for z in (16, 32, 64)]
    return {_cell_key(c): c for c in cells}


def e6_dists() -> dict[str, ScenarioDist]:
    return {
        k: ScenarioDist(k, "obstacles", (c["robots"],), (c["size"],), (c["density"],),
                        (E6_OBSTACLES,), E6_MAX_STEPS, tasks_per_robot=c["tasks_per_robot"])
        for k, c in e6_cells().items()
    }  # fmt: skip


def e6_tasks(root: Path = Path()) -> list[EvalTask]:
    p = policies(root)
    ctrls: list[tuple[str, str, str | None, dict[str, Any]]] = [("baseline", "baseline", None, {})]
    for fam in ("madql", "mappo", "ippo"):
        f_label, f_ctrl, f_ck = p[fam][MEDIAN_SEED[fam] - 1]
        ctrls.append((f_label, f_ctrl, f_ck, RSD))
    centre = {k: v for k, v in E6_CENTRE.items() if k != "robots"}
    n_sweep = {k for k, c in e6_cells().items() if all(c[f] == v for f, v in centre.items())}
    out: list[EvalTask] = []
    for key in e6_cells():
        planners = PLANNERS if key in n_sweep else ("astar",)
        for pl in planners:
            for label, ctrl, ck, extra in ctrls:
                out += [EvalTask(ctrl, key, s, planner=pl, block="E6", checkpoint=ck,
                                 label=label, **extra) for s in TEST_BLOCKS["E6"]]  # fmt: skip
    return out


def summary() -> dict[str, int]:
    e5 = e5_tasks()
    return {**{f"E5/{k}": len(v) for k, v in e5.items()},
            "E5": sum(len(v) for v in e5.values()), "E6": len(e6_tasks())}  # fmt: skip


def asdicts(tasks: list[EvalTask]) -> list[dict[str, Any]]:
    return [asdict(t) for t in tasks]


def e5_smoke_tasks(seed: int = 10_020, root: Path = Path()) -> list[EvalTask]:
    """One task per distinct E5 arm configuration, moved to validation block B (``seed`` must
    lie in 10 020–10 099): never a test seed. 195 configurations."""
    from dataclasses import replace

    from .final_eval import task_key

    out: dict[str, EvalTask] = {}
    for arm in e5_tasks(root).values():
        for t in arm:
            s = replace(t, seed=seed, block="B")
            out.setdefault(task_key(s), s)
    return list(out.values())


def e6_smoke_tasks(seed: int = 10_020, root: Path = Path()) -> list[EvalTask]:
    """One task per distinct E6 configuration (cell × controller × planner), moved to
    validation block B (``seed`` in 10 020–10 099): never a test seed. 88 configurations."""
    from dataclasses import replace

    from .final_eval import task_key

    out: dict[str, EvalTask] = {}
    for t in e6_tasks(root):
        s = replace(t, seed=seed, block="B")
        out.setdefault(task_key(s), s)
    return list(out.values())
