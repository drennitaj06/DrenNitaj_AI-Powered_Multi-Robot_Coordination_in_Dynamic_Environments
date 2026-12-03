"""E6 analysis (scalability; ``05`` §B.4; design approved 2026-11-30: K = 8 with 4 random walks
and 4 patrols, T = 400 in every cell; learned controllers in R + S + D). Reads records only.

* **Integrity:** expected 1 760 tasks, status counts, every ``timeout`` / ``error`` (including
  scenario-generation or validation failures) listed with its message, missing tasks, pairing.
* **Obstacle density per cell:** K / (W·H) and K / free cells (mean over the cell's E6 instances,
  regenerated from the scenario generator: no episode is run). Fixed K gives different densities
  across map sizes and map densities; this table makes that explicit.
* **Outcome per cell × controller × planner:** episodes ``ok``; **completed** (every task
  delivered, ``terminated``); **truncated** (horizon T = 400 reached with tasks undelivered);
  ``timeout`` (10-min cap) and ``error`` counts; completion Σ delivered / Σ released (undelivered
  tasks are never counted as delivered) with a 95 % bootstrap CI over the cell's 20 test seeds;
  undelivered tasks; mean steps; conflicts per episode; **flow time, delivered tasks only**
  (conditional on delivery) next to its lower bound over all released tasks
  (``final_analysis.flow_lower_bound``), flagged when completion < 0.95.
* **Step-time breakdown:** mean ``prepare_s`` per step (events, obstacles, allocation, planning)
  and ``act_s`` per step (controller inference). Arbitration time is not separated in
  ``run_episode`` records and is reported as not measured.
* **Scaling:** log–log exponent of wall time per step (Σ wall / Σ steps per N) vs N on the
  N-sweep, per controller and planner (least squares, ``stats.loglog_fit``). CI (revised
  2026-12-01, audit C3): percentile bootstrap that resamples the 20 test seeds **within each
  robot-count level** independently and refits the exponent (10 000 resamples). Sensitivity: the
  same with one seed draw shared by all levels (``*_joint``; the cells of one seed share the map)
  and the original bootstrap over the 5 points (``*_points``, kept for traceability). A fitted
  exponent describes the measured range N = 2–32 only; it is not an asymptotic bound.
* **Step time vs the 100 ms/step (10 steps/s) reference:** measured under 10 concurrent worker
  processes; not the single-process NFR-PERF-2 benchmark.
* **E6 is descriptive:** no hypothesis tests (section "Methodology and limitations").
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from robocoord.experiments.final_analysis import (
    FLOW_COMPLETION_MIN,
    _f,
    _table,
    flow_lower_bound,
    load,
)
from robocoord.experiments.final_eval import TEST_BLOCKS, pairing_errors, task_key
from robocoord.experiments.final_tasks import E6_OBSTACLES, e6_cells, e6_dists, e6_tasks
from robocoord.experiments.stats import loglog_fit

Record = dict[str, Any]
EXPECTED = 1_760
N_BOOT = 10_000


def _seed_ci(num: Sequence[float], den: Sequence[float]) -> tuple[float, float]:
    """95 % percentile CI of Σ num / Σ den, resampling episodes (one per test seed here)."""
    a, b = np.asarray(num, dtype=np.float64), np.asarray(den, dtype=np.float64)
    if a.size == 0 or b.sum() == 0:
        return float("nan"), float("nan")
    idx = np.random.default_rng(0).integers(0, a.size, size=(N_BOOT, a.size))
    sb = b[idx].sum(axis=1)
    ratio = np.divide(a[idx].sum(axis=1), sb, out=np.full(N_BOOT, np.nan), where=sb > 0)
    lo, hi = np.nanquantile(ratio, [0.025, 0.975])
    return float(lo), float(hi)


_SPEC_CACHE: dict[tuple[str, int], tuple[list[int], int]] = {}


def flow_bound(r: Record) -> float | None:
    """Lower bound of flow time over all released tasks (scenario generation only)."""
    k = (str(r["level"]), int(r["seed"]))
    if k not in _SPEC_CACHE:
        spec = e6_dists()[k[0]].sample(k[1])
        _SPEC_CACHE[k] = ([t.release for t in spec.tasks], int(spec.arrivals.until))
    return flow_lower_bound(r, *_SPEC_CACHE[k])


def density_table(seeds: Sequence[int] = tuple(TEST_BLOCKS["E6"])) -> list[dict[str, Any]]:
    """Obstacle density per cell; free cells averaged over the cell's instances (generation
    only, deterministic)."""
    rows = []
    dists = e6_dists()
    for key, c in e6_cells().items():
        free = [dists[key].sample(s).grid.num_free() for s in seeds]
        area = c["size"] ** 2
        rows.append({
            "cell": key, "robots": c["robots"], "size": c["size"], "density": c["density"],
            "tasks": c["robots"] * c["tasks_per_robot"], "K": E6_OBSTACLES,
            "K_per_area": E6_OBSTACLES / area, "free_cells_mean": float(np.mean(free)),
            "K_per_free_cell": float(np.mean([E6_OBSTACLES / f for f in free])),
            "robots_per_free_cell": float(np.mean([c["robots"] / f for f in free])),
        })  # fmt: skip
    return rows


def outcomes(recs: Sequence[Record]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, str], list[Record]] = defaultdict(list)
    for r in recs:
        task = json.loads(r["key"])
        groups[(task["level"], task["label"], task["planner"])].append(r)
    rows = []
    for (cell, label, planner), rs in sorted(groups.items()):
        ok = [r for r in rs if r["status"] == "ok"]
        st = Counter(r["status"] for r in rs)
        rel = sum(int(r["released"]) for r in ok)
        steps = sum(int(r["steps"]) for r in ok)
        c_lo, c_hi = _seed_ci([r["delivered"] for r in ok], [r["released"] for r in ok])
        w_lo, w_hi = _seed_ci([1e3 * float(r["wall_s"]) for r in ok], [r["steps"] for r in ok])
        flows = [float(r["mean_flow_time"]) for r in ok if r.get("mean_flow_time") is not None]
        bounds = [b for r in ok if (b := flow_bound(r)) is not None]
        completion = sum(int(r["delivered"]) for r in ok) / rel if rel else None
        rows.append({
            "cell": cell, "controller": label, "planner": planner, "episodes": len(rs),
            "ok": st.get("ok", 0), "timeout": st.get("timeout", 0), "error": st.get("error", 0),
            "completed": sum(bool(r["terminated"]) for r in ok),
            "truncated": sum(not r["terminated"] for r in ok),
            "completion": completion, "completion_low": c_lo, "completion_high": c_hi,
            "undelivered": sum(int(r["released"]) - int(r["delivered"]) for r in ok),
            "mean_steps": steps / len(ok) if ok else None,
            "flow_time_delivered_only": float(np.mean(flows)) if flows else None,
            "flow_time_lb_all_released": float(np.mean(bounds)) if bounds else None,
            "flow_caveat": "delivered-only; completion < 0.95"
            if completion is not None and completion < FLOW_COMPLETION_MIN else "",
            "conflicts_per_episode": float(np.mean([r["conflicts_total"] for r in ok]))
            if ok else None,
            "prepare_ms_per_step": 1e3 * sum(float(r["prepare_s"]) for r in ok) / steps
            if steps else None,
            "act_ms_per_step": 1e3 * sum(float(r["act_s"]) for r in ok) / steps if steps else None,
            "wall_ms_per_step": 1e3 * sum(float(r["wall_s"]) for r in ok) / steps
            if steps else None,
            "wall_ms_low": w_lo, "wall_ms_high": w_hi,
        })  # fmt: skip
    return rows


MS_TARGET = 100.0  # 10 steps/s reference (NFR-PERF-2 figure; E6 is not that benchmark)
SCALING_BOOT = 10_000


def _sweep() -> dict[str, int]:
    return {k: c["robots"] for k, c in e6_cells().items()
            if c["tasks_per_robot"] == 2 and c["size"] == 32 and c["density"] == 0.15}  # fmt: skip


def seed_bootstrap_exponent(
    levels: dict[int, list[Record]],
    *,
    joint: bool = False,
    n_boot: int = SCALING_BOOT,
    seed: int = 0,
) -> tuple[float, float]:
    """95 % percentile CI of the log–log slope of Σ wall / Σ steps (ms/step) against N.

    Each replicate resamples the test seeds with replacement **within each robot-count level**
    (independently per level; ``joint=True`` draws one seed sample shared by all levels, keeping
    the seed pairing across levels), recomputes each level's ms/step as a ratio of sums and refits
    the least-squares slope in log–log space. Assumes the seeds are exchangeable within a level
    and treats the N levels as fixed design points."""
    ns = sorted(levels)
    if len(ns) < 2:  # a slope needs at least two robot-count levels
        return float("nan"), float("nan")
    x = np.log(np.asarray(ns, dtype=np.float64))
    xc = x - x.mean()
    rng = np.random.default_rng(seed)
    ys = np.empty((n_boot, len(ns)))
    ordered = [sorted(levels[n], key=lambda r: int(r["seed"])) for n in ns]
    m = min(len(o) for o in ordered)
    shared = rng.integers(0, m, size=(n_boot, m)) if joint else None
    for j, recs in enumerate(ordered):
        w = np.array([float(r["wall_s"]) for r in recs])
        st = np.array([float(r["steps"]) for r in recs])
        idx = shared if shared is not None else rng.integers(0, len(recs), (n_boot, len(recs)))
        ys[:, j] = np.log(1e3 * w[idx].sum(axis=1) / st[idx].sum(axis=1))
    slopes = ((ys - ys.mean(axis=1, keepdims=True)) * xc).sum(axis=1) / (xc**2).sum()
    lo, hi = np.quantile(slopes, [0.025, 0.975])
    return float(lo), float(hi)


def scaling(rows: Sequence[dict[str, Any]], recs: Sequence[Record]) -> list[dict[str, Any]]:
    """Exponent of wall time per step vs N on the N-sweep (centre factors fixed): point estimate
    from the per-level ratios of sums; CI from the seed-level bootstrap (primary), the joint-seed
    bootstrap and the first version's 5-point bootstrap (sensitivity / traceability)."""
    sweep = _sweep()
    series: dict[tuple[str, str], list[tuple[int, float]]] = defaultdict(list)
    for r in rows:
        if r["cell"] in sweep and r["wall_ms_per_step"] is not None:
            series[(r["controller"], r["planner"])].append(
                (sweep[r["cell"]], r["wall_ms_per_step"])
            )
    by_level: dict[tuple[str, str], dict[int, list[Record]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for r in recs:
        if r.get("status") == "ok" and r["level"] in sweep:
            task = json.loads(r["key"])
            by_level[(task["label"], task["planner"])][sweep[r["level"]]].append(r)
    out = []
    for (ctrl, pl), pts in sorted(series.items()):
        pts.sort()
        fit = loglog_fit([p[0] for p in pts], [p[1] for p in pts])
        lv = by_level[(ctrl, pl)]
        lo, hi = seed_bootstrap_exponent(lv)
        jlo, jhi = seed_bootstrap_exponent(lv, joint=True)
        out.append({"controller": ctrl, "planner": pl, "points": len(pts),
                    "N": [p[0] for p in pts], "wall_ms_per_step": [p[1] for p in pts],
                    "seeds_per_level": sorted({len(v) for v in lv.values()}),
                    "exponent": fit.exponent, "low": lo, "high": hi,
                    "low_joint": jlo, "high_joint": jhi,
                    "low_points": fit.low, "high_points": fit.high})  # fmt: skip
    return out


def step_time_reference(scal: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Wall time per step on the N-sweep against the 100 ms/step reference (descriptive)."""
    return [{"controller": s["controller"], "planner": s["planner"], "N": n,
             "wall_ms_per_step": ms, "below_100_ms": ms < MS_TARGET}
            for s in scal for n, ms in zip(s["N"], s["wall_ms_per_step"], strict=True)]  # fmt: skip


def _threshold_text(scal: Sequence[dict[str, Any]], planner: str) -> list[str]:
    out = []
    for s in scal:
        if s["planner"] != planner:
            continue
        pairs = list(zip(s["N"], s["wall_ms_per_step"], strict=True))
        meet = [str(n) for n, ms in pairs if ms < MS_TARGET]
        miss = [str(n) for n, ms in pairs if ms >= MS_TARGET]
        out.append(f"- {s['controller']} ({planner}): below 100 ms/step at N = "
                   f"{', '.join(meet) or 'none'}; at or above it at N = "
                   f"{', '.join(miss) or 'none'}.")  # fmt: skip
    return out


def analyse(recs: Sequence[Record], expected: set[str] | None = None) -> dict[str, Any]:
    """``expected``: task keys of the official E6 task list (``main`` passes
    ``{task_key(t) for t in e6_tasks()}``, which needs the local checkpoint selections). Without
    it the missing-task check is reported as ``"not checked"``; nothing else changes."""
    st = Counter(r["status"] for r in recs)
    rows = outcomes(recs)
    scal = scaling(rows, recs)
    return {
        "integrity": {
            "records": len(recs),
            "expected": EXPECTED,
            "status": dict(st),
            "missing_tasks": (
                "not checked" if expected is None else len(expected - {r["key"] for r in recs})
            ),
            "duplicate_keys": len(recs) - len({r["key"] for r in recs}),
            "pairing_errors": pairing_errors(recs),
            "physical_collisions": int(sum(int(r.get("physical_collisions") or 0) for r in recs)),
            "not_ok": [
                {
                    "cell": json.loads(r["key"])["level"],
                    "label": r["label"],
                    "planner": json.loads(r["key"])["planner"],
                    "seed": r["seed"],
                    "status": r["status"],
                    "detail": r.get("detail"),
                }
                for r in recs
                if r["status"] != "ok"
            ],
        },
        "density": density_table(),
        "outcomes": rows,
        "scaling": scal,
        "step_time_reference": step_time_reference(scal),
        "not_measured": ["arbitration time per step", "blocked moves"],
    }


METHODOLOGY = [
    "## Methodology and limitations",
    "",
    "- **E6 is descriptive. It contains no hypothesis tests** and reports no p-values or "
    "statistical significance.",
    "- Each interval is a 95 % percentile bootstrap over the 20 test seeds of one cell and "
    "configuration. Comparing controllers through their separate intervals is **not** a paired "
    "statistical test; non-overlapping intervals must not be presented as proof of statistical "
    "significance.",
    "- A completion interval of [1, 1] occurs when all 20 seeds complete every task; it reflects "
    "the bootstrap over those 20 seeds and does **not** establish certainty.",
    "- **Wall time** was measured with 10 concurrent worker processes (`--workers 10`, each "
    "single-threaded) on a machine with 10 physical / 12 logical cores while other desktop "
    "applications were running. All step times are measurements under concurrent system load, "
    "not isolated single-process benchmarks. RRT* episodes were scheduled first and A* episodes "
    "later, partly while the queue drained.",
    "- During roughly the first five minutes, light interactive work (a short unit-test run and "
    "the smoke-test analysis) ran alongside the campaign. The comparison of early records with "
    "later records of the same configuration covered only 2 configuration groups and does "
    "**not** establish that this activity had no effect.",
    "- **Scaling exponents** describe only the measured range of 2–32 robots; they are not "
    "asymptotic complexity bounds.",
    "- Flow time is *delivered tasks only*. Its all-released-task lower bound (here and in E5) "
    "also uses scheduled release times regenerated from the scenario generator "
    "(deterministic; no episode is run), not exclusively the stored episode records.",
    "- Fixed K = 8 makes obstacle density per free cell differ about 16-fold between 16×16 and "
    "64×64 maps (density table).",
]


def render(a: dict[str, Any]) -> str:
    i = a["integrity"]
    lines = ["# E6 results (generated by `robocoord.experiments.final_analysis_e6`)", "",
             "Design: K = 8 (4 random walks, 4 patrols) and T = 400 in every cell; learned "
             "controllers with R + S + D. Truncated = horizon reached with undelivered tasks.",
             "CIs: 95 % percentile bootstrap over the cell's 20 test seeds (one episode per seed "
             "and configuration). Flow time is *delivered tasks only* (conditional on delivery); "
             "the lower bound counts every released task (undelivered ones at t_end − release).",
             "",
             "## Integrity", "",
             f"- records {i['records']} / expected {i['expected']}; missing {i['missing_tasks']};"
             f" duplicates {i['duplicate_keys']}; status {i['status']}",
             f"- pairing errors {len(i['pairing_errors'])}; physical collisions "
             f"{i['physical_collisions']}", ""]  # fmt: skip
    if i["not_ok"]:
        lines += _table(i["not_ok"], ["cell", "label", "planner", "seed", "status", "detail"])
    lines += ["", "## Obstacle density (fixed K: densities differ across sizes)", "",
              *_table(a["density"], ["cell", "robots", "size", "density", "tasks", "K",
                                     "K_per_area", "free_cells_mean", "K_per_free_cell",
                                     "robots_per_free_cell"]),
              "", "## Outcomes", "",
              *_table(a["outcomes"], ["cell", "controller", "planner", "episodes", "ok",
                                      "timeout", "error", "completed", "truncated", "completion",
                                      "completion_low", "completion_high", "undelivered",
                                      "mean_steps", "conflicts_per_episode",
                                      "flow_time_delivered_only", "flow_time_lb_all_released",
                                      "flow_caveat", "prepare_ms_per_step", "act_ms_per_step",
                                      "wall_ms_per_step", "wall_ms_low", "wall_ms_high"]),
              "", "## Scaling of wall time per step with N (log–log exponent)", "",
              "N-sweep cells (32×32, 15 % walls, 2 tasks per robot), N = 2, 4, 8, 16, 32. "
              "`exponent`: least-squares slope of log(Σ wall / Σ steps) on log N. `low`/`high` "
              "(primary, revised): 95 % percentile bootstrap resampling the 20 test seeds within "
              "each robot-count level independently (10 000 resamples), assuming the seeds are "
              "exchangeable within a level and the N levels are fixed design points. "
              "`*_joint`: one seed draw shared by all levels (the cells of one seed share the "
              "map). `*_points`: the first version's bootstrap over the 5 points, kept for "
              "traceability. The exponent describes the measured range N = 2–32 only.", "",
              *_table(a["scaling"], ["controller", "planner", "points", "exponent", "low",
                                     "high", "low_joint", "high_joint", "low_points",
                                     "high_points"]),
              "", "## Step time against the 100 ms/step (10 steps/s) reference", "",
              "Descriptive, from the N-sweep. These are wall times under 10 concurrent worker "
              "processes, **not** the isolated single-process NFR-PERF-2 benchmark (the viewer "
              "benchmark measures one process); they must not be cited as NFR-PERF-2 evidence.",
              "", *_threshold_text(a["scaling"], "rrtstar"),
              *_threshold_text(a["scaling"], "astar"), "",
              *_table(a["step_time_reference"], ["controller", "planner", "N",
                                                 "wall_ms_per_step", "below_100_ms"]),
              "", *METHODOLOGY,
              "", f"Not measured: {', '.join(a['not_measured'])}.", ""]  # fmt: skip
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="E6 analysis (reads records only)")
    ap.add_argument("records", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    res = analyse(load(a.records), {task_key(t) for t in e6_tasks()})
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "analysis.json").write_text(json.dumps(res, indent=1, default=str), "utf-8")
    (a.out / "tables.md").write_text(render(res), "utf-8")
    print(json.dumps({k: v for k, v in res["integrity"].items() if k != "not_ok"}
                     | {"not_ok": len(res["integrity"]["not_ok"])}, indent=1))  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "_f",
    "analyse",
    "density_table",
    "main",
    "outcomes",
    "render",
    "scaling",
    "seed_bootstrap_exponent",
    "step_time_reference",
]
