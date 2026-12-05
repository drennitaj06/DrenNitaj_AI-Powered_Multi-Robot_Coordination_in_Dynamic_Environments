"""E7 analysis (Issue #7; protocol Revision 4 §5 and §9; statistics of ``05`` §B.3 as applied in the
E5 v2 analysis). Reads ``results/final/e7/records.jsonl`` only (never writes it).

**Unit and pairing.** E7 runs exactly one episode per (family, arm, seed), so the seed is both the
independent unit and the pairing key: for arms X and Y of one family, d_s = m_X(s) − m_Y(s) over
the 50 seeds 20 300–20 349. (In E5 several episodes shared a seed and were averaged per seed;
with one episode per seed the seed-level and episode-level analyses coincide.) The three
families are analysed separately; nothing is pooled across families for a test.

**Comparison families** (protocol §5: "E7 OFF arms" answer the question; the R+S+D arms are added
as a separate family; the E5 structure is reused per data family):

* ``off`` (tested): MADQL-OFF and MAPPO-OFF − baseline and − reference; completion, flow time
  (delivered tasks only), proposed conflicts per episode. Holm per metric over the 4 comparisons.
* ``h4`` (tested): learned OFF − reference; conflicts per episode and per 100 robot-steps. Holm per
  metric over 2.
* ``f1`` (tested): R+S+D − OFF per learned policy; completion, flow time (delivered only),
  robot–obstacle conflicts. Holm per metric over 2.
* ``f2`` (descriptive): the R+S+D arms − baseline and − reference; paired bootstrap CI only.

**Statistics.** Mean paired difference with a 95 % percentile paired bootstrap over seeds
(10 000 resamples, seed 0); two-sided Wilcoxon signed-rank test (``zero_method="wilcox"``: zero
differences dropped, their number reported; p = 1 when every difference is 0); Holm–Bonferroni
within each (data family, comparison family, metric); matched-pairs rank-biserial r; α = 0.05.
No family-wise error rate across families is claimed. A seed with a missing value (flow time of
an episode without any delivery) is excluded from that comparison and counted.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from robocoord.experiments.e7 import ARMS, FAMILIES, arm_of
from robocoord.experiments.stats import holm, paired_bootstrap, rank_biserial, wilcoxon_p

Record = dict[str, Any]
RECORDS = Path("results/final/e7/records.jsonl")
OUT = Path("results/final/e7/analysis")
SEEDS = tuple(range(20_300, 20_350))
ALPHA = 0.05
N_BOOT = 10_000
ARM_NAMES = tuple(a.name for a in ARMS)


def _ro(r: Record) -> float:
    c = r.get("conflicts") or {}
    return float(c.get("ROv", 0) + c.get("ROs", 0))


#: metric -> (getter, direction of improvement)
METRICS: dict[str, tuple[Callable[[Record], float | None], str]] = {
    "completion": (lambda r: r["completion"], "higher"),
    "flow_time_delivered_only": (lambda r: r["mean_flow_time"], "lower"),
    "conflicts_total": (lambda r: r["conflicts_total"], "lower"),
    "conflicts_per_100": (lambda r: r["conflicts_per_100"], "lower"),
    "ro_conflicts": (_ro, "lower"),
}

FAMILY_SPECS: dict[str, tuple[list[tuple[str, str]], tuple[str, ...], bool]] = {
    "off": ([("madql-s2-off", "baseline"), ("madql-s2-off", "reference"),
             ("mappo-s3-off", "baseline"), ("mappo-s3-off", "reference")],
            ("completion", "flow_time_delivered_only", "conflicts_total"), True),
    "h4": ([("madql-s2-off", "reference"), ("mappo-s3-off", "reference")],
           ("conflicts_total", "conflicts_per_100"), True),
    "f1": ([("madql-s2-rsd", "madql-s2-off"), ("mappo-s3-rsd", "mappo-s3-off")],
           ("completion", "flow_time_delivered_only", "ro_conflicts"), True),
    "f2": ([("madql-s2-rsd", "baseline"), ("madql-s2-rsd", "reference"),
            ("mappo-s3-rsd", "baseline"), ("mappo-s3-rsd", "reference")],
           ("completion", "flow_time_delivered_only", "conflicts_total"), False),
}  # fmt: skip


# ------------------------------------------------------------------ loading and indexing
def load(path: Path = RECORDS) -> list[Record]:
    return [json.loads(x) for x in path.read_text("utf-8").splitlines() if x.strip()]


def index(recs: Sequence[Record]) -> tuple[dict[tuple[str, str, int], Record], dict[str, Any]]:
    """``{(family, arm, seed): record}``; refuses duplicates; reports missing / non-ok."""
    out: dict[tuple[str, str, int], Record] = {}
    dup: list[tuple[str, str, int]] = []
    for r in recs:
        k = (r["level"], arm_of(json.loads(r["key"])), int(r["seed"]))
        if k in out:
            dup.append(k)
        out[k] = r
    if dup:
        raise ValueError(f"duplicate E7 records for {sorted(set(dup))[:5]}")
    expected = {(f, a, s) for f in FAMILIES for a in ARM_NAMES for s in SEEDS}
    info = {"records": len(recs), "expected": len(expected),
            "missing": sorted(expected - set(out)), "unexpected": sorted(set(out) - expected),
            "not_ok": sorted(k for k, r in out.items() if r.get("status") != "ok"),
            "status": dict(Counter(r.get("status") for r in recs))}  # fmt: skip
    return out, info


# ------------------------------------------------------------------ paired statistics
def paired_test(x: Sequence[float], y: Sequence[float], *, n_boot: int = N_BOOT) -> dict[str, Any]:
    """Seed-paired statistics of x − y (one value per seed on each side)."""
    from scipy.stats import wilcoxon  # type: ignore[import-untyped]

    xa, ya = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    d = xa - ya
    est = paired_bootstrap(list(xa), list(ya), n_boot=n_boot)
    nz = int(np.count_nonzero(d))
    if nz == 0:
        w_stat, p = None, 1.0
    else:
        res = wilcoxon(d, zero_method="wilcox", alternative="two-sided")
        w_stat, p = float(res.statistic), float(res.pvalue)
    assert p == wilcoxon_p(list(xa), list(ya))  # the project's convention, unchanged
    return {"n_pairs": int(d.size), "n_nonzero": nz, "zero_differences": int(d.size - nz),
            "mean_x": float(xa.mean()), "mean_y": float(ya.mean()),
            "median_x": float(np.median(xa)), "median_y": float(np.median(ya)),
            "mean_diff": est.value, "low": est.low, "high": est.high,
            "ci_excludes_0": bool(est.low > 0 or est.high < 0),
            "median_diff": float(np.median(d)), "wilcoxon_W": w_stat,
            "wilcoxon_method": wilcoxon_method(d) if nz else "none", "p": p,
            "p_exact": signed_rank_exact_p(d),
            "r": rank_biserial(list(xa), list(ya))}  # fmt: skip


def _abs_ranks(d: np.ndarray) -> np.ndarray:
    """Average ranks of |d| (d without zeros)."""
    order = np.argsort(np.abs(d), kind="stable")
    absd = np.abs(d)[order]
    ranks = np.empty(d.size)
    i = 0
    while i < d.size:
        j = i
        while j + 1 < d.size and absd[j + 1] == absd[i]:
            j += 1
        ranks[order[i : j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def wilcoxon_method(d: Sequence[float] | np.ndarray) -> str:
    """The method SciPy 1.18 ``wilcoxon(method="auto")`` selects for these differences (zeros
    included, as passed): ``exact`` without ties or zeros (n ≤ 50); a complete sign-flip
    ``permutation`` when n ≤ 13; otherwise the normal approximation (``asymptotic``)."""
    a = np.asarray(d, dtype=float)
    nz = a[a != 0]
    ties = nz.size != np.unique(np.abs(nz)).size
    if a.size > 50:
        return "asymptotic"
    if not ties and nz.size == a.size:
        return "exact"
    return "permutation" if a.size <= 13 else "asymptotic"


def signed_rank_exact_p(d: Sequence[float] | np.ndarray) -> float:
    """Exact two-sided p of the Wilcoxon signed-rank test conditional on the observed ranks
    (zeros dropped, average ranks for ties): the distribution of T+ over all 2^n sign
    assignments, by dynamic programming over doubled (integer) ranks. Sensitivity only."""
    a = np.asarray(d, dtype=float)
    nz = a[a != 0]
    if nz.size == 0:
        return 1.0
    r2 = np.rint(2 * _abs_ranks(nz)).astype(int)
    dist = np.zeros(int(r2.sum()) + 1)
    dist[0] = 1.0
    for v in r2:
        shifted = np.zeros_like(dist)
        shifted[v:] = dist[: dist.size - v]
        dist = dist + shifted
    dist /= dist.sum()
    centre = r2.sum() / 2
    t_obs = int(r2[nz > 0].sum())
    dev = np.abs(np.arange(dist.size) - centre)
    return float(min(1.0, dist[dev >= abs(t_obs - centre) - 1e-9].sum()))


def _pairs(idx: dict[tuple[str, str, int], Record], family: str, a: str, b: str,
           metric: str) -> tuple[list[float], list[float], int]:  # fmt: skip
    get = METRICS[metric][0]
    x, y, excluded = [], [], 0
    for s in SEEDS:
        ra, rb = idx.get((family, a, s)), idx.get((family, b, s))
        va = get(ra) if ra and ra.get("status") == "ok" else None
        vb = get(rb) if rb and rb.get("status") == "ok" else None
        if va is None or vb is None:
            excluded += 1
            continue
        x.append(float(va))
        y.append(float(vb))
    return x, y, excluded


def comparisons(idx: dict[tuple[str, str, int], Record],
                *, n_boot: int = N_BOOT) -> list[dict[str, Any]]:  # fmt: skip
    rows: list[dict[str, Any]] = []
    for fam in FAMILIES:
        for cfam, (pairs, metrics, tested) in FAMILY_SPECS.items():
            for metric in metrics:
                block = []
                for a, b in pairs:
                    x, y, excl = _pairs(idx, fam, a, b, metric)
                    row = {"family": fam, "comparison_family": cfam, "metric": metric,
                           "direction": METRICS[metric][1], "x": a, "y": b, "excluded": excl,
                           "tested": tested, **paired_test(x, y, n_boot=n_boot)}  # fmt: skip
                    block.append(row)
                if tested:
                    adj = holm([r["p"] for r in block])
                    adj_x = holm([r["p_exact"] for r in block])
                    for r, h, hx in zip(block, adj, adj_x, strict=True):
                        r.update(holm_p=h, holm_m=len(block), significant=h < ALPHA,
                                 holm_p_exact=hx, significant_exact=hx < ALPHA)  # fmt: skip
                else:
                    for r in block:
                        r.update(p=None, wilcoxon_W=None, wilcoxon_method=None, p_exact=None,
                                 holm_p=None, holm_m=None, significant=None,
                                 holm_p_exact=None, significant_exact=None)  # fmt: skip
                rows += block
    _flow_caveats(idx, rows)
    return rows


def _flow_caveats(idx: dict[tuple[str, str, int], Record], rows: list[dict[str, Any]]) -> None:
    """Flow time over delivered tasks only is not comparable between arms that leave tasks
    undelivered (E5 v2 rule: caveat when either arm's mean completion is below 0.95)."""
    comp = {(f, a): float(np.mean([idx[(f, a, s)]["completion"] for s in SEEDS
                                   if (f, a, s) in idx] or [0.0]))
            for f in FAMILIES for a in ARM_NAMES}  # fmt: skip
    for r in rows:
        if r["metric"] == "flow_time_delivered_only":
            r["flow_caveat"] = min(comp[(r["family"], r["x"])], comp[(r["family"], r["y"])]) < 0.95


SENS_KEYS = ("family", "comparison_family", "x", "y", "metric", "n_nonzero", "wilcoxon_method",
             "p", "holm_p", "p_exact", "holm_p_exact", "low", "high", "significant",
             "significant_exact", "ci_excludes_0")  # fmt: skip


def sensitivity(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Tested rows whose Holm decision differs between the primary (SciPy default) p and the
    exact signed-rank p, or disagrees with the bootstrap CI excluding 0."""
    out = []
    for r in rows:
        if not r["tested"]:
            continue
        if r["significant"] != r["significant_exact"] or r["significant"] != r["ci_excludes_0"]:
            out.append({k: r[k] for k in SENS_KEYS})
    return out


# ------------------------------------------------------------------ descriptive
def _boot_mean(v: Sequence[float], n_boot: int = N_BOOT) -> tuple[float, float]:
    a = np.asarray(v, dtype=float)
    pick = np.random.default_rng(0).integers(0, a.size, size=(n_boot, a.size))
    lo, hi = np.quantile(a[pick].mean(axis=1), [0.025, 0.975])
    return float(lo), float(hi)


def descriptive(
    idx: dict[tuple[str, str, int], Record],
    flow_lb: dict[tuple[str, int, str], float] | None = None,
) -> list[dict[str, Any]]:
    rows = []
    for fam in FAMILIES:
        for arm in ARM_NAMES:
            rs = [idx[(fam, arm, s)] for s in SEEDS if (fam, arm, s) in idx]
            comp = [float(r["completion"]) for r in rs]
            flows = [float(r["mean_flow_time"]) for r in rs if r["mean_flow_time"] is not None]
            c_lo, c_hi = _boot_mean(comp)
            conf = [float(r["conflicts_total"]) for r in rs]
            k_lo, k_hi = _boot_mean(conf)
            f_lo, f_hi = _boot_mean(flows) if flows else (None, None)
            full = [bool(r["terminated"]) and r["delivered"] == r["released"] for r in rs]
            sup = [r["supervisor_stats"]["modified_share"] for r in rs if r.get("supervisor_stats")]
            row = {
                "family": fam, "arm": arm, "seeds": len(rs),
                "completion_mean": float(np.mean(comp)), "completion_low": c_lo,
                "completion_high": c_hi,
                "completion_pooled": sum(r["delivered"] for r in rs)
                / sum(r["released"] for r in rs),
                "episodes_all_tasks_delivered": int(sum(full)),
                "episodes_at_step_limit": int(sum(not r["terminated"] for r in rs)),
                "tasks_delivered": int(sum(r["delivered"] for r in rs)),
                "tasks_released": int(sum(r["released"] for r in rs)),
                "flow_delivered_only_mean": float(np.mean(flows)) if flows else None,
                "flow_low": f_lo,
                "flow_high": f_hi,
                "flow_episodes": len(flows),
                "physical_collisions": int(sum(r["physical_collisions"] for r in rs)),
                "conflicts_mean": float(np.mean(conf)),
                "conflicts_low": k_lo,
                "conflicts_high": k_hi,
                "conflicts_per_100_mean": float(np.mean([r["conflicts_per_100"] for r in rs])),
                **{f"conf_{k}_mean": float(np.mean([r["conflicts"][k] for r in rs]))
                   for k in ("RRv", "RRs", "ROv", "ROs", "INV")},
                "wait_ratio_mean": float(np.mean([r["wait_ratio"] for r in rs])),
                "steps_mean": float(np.mean([r["steps"] for r in rs])),
                "planner_calls_mean": float(np.mean([r["planner_calls"] for r in rs])),
                "deviation_per_100_mean": float(
                    np.mean([r["deviation_rate_per_100"] for r in rs])
                ),
                "wall_s_mean": float(np.mean([r["wall_s"] for r in rs])),
                "wall_ms_per_step": 1e3
                * sum(r["wall_s"] for r in rs)
                / sum(r["steps"] for r in rs),
                "supervisor_modified_share_mean": float(np.mean(sup)) if sup else None,
            }  # fmt: skip
            if flow_lb is not None:
                lbs = [flow_lb[(fam, s, arm)] for s in SEEDS if (fam, s, arm) in flow_lb]
                row["flow_lb_all_released_mean"] = float(np.mean(lbs)) if lbs else None
            rows.append(row)
    return rows


def flow_bounds(idx: dict[tuple[str, str, int], Record],
                sources: dict[str, Any]) -> dict[tuple[str, int, str], float]:  # fmt: skip
    """All-released-task lower bound of flow time per episode (as E5 v2): scheduled release
    times from the scenario (regenerated, deterministic), online arrivals at ``until``."""
    from robocoord.experiments.final_analysis import flow_lower_bound

    out = {}
    for fam in FAMILIES:
        for s in SEEDS:
            spec = sources[fam].sample(s)
            rel = [t.release for t in spec.tasks]
            for arm in ARM_NAMES:
                r = idx.get((fam, arm, s))
                if r is not None and r.get("status") == "ok":
                    lb = flow_lower_bound(r, rel, int(spec.arrivals.until))
                    if lb is not None:
                        out[(fam, s, arm)] = lb
    return out


def structure(sources: dict[str, Any]) -> list[dict[str, Any]]:
    """Map and task structure per family (scenario generation only, no episode)."""
    from robocoord.core.distance import DistanceOracle

    rows = []
    for fam in FAMILIES:
        free_n, corridor, dead_end, dist, detour = [], [], [], [], []
        for s in SEEDS:
            spec = sources[fam].sample(s)
            g = spec.grid
            free = g.free_cells()
            deg = [sum(1 for _ in g.neighbors(c)) for c in free]
            free_n.append(len(free))
            corridor.append(float(np.mean([d <= 2 for d in deg])))
            dead_end.append(float(np.mean([d == 1 for d in deg])))
            oracle = DistanceOracle(g)
            for t in spec.tasks:
                dd = oracle.distance(t.pickup, t.dropoff)
                if dd is not None:
                    dist.append(dd)
                    man = abs(t.pickup[0] - t.dropoff[0]) + abs(t.pickup[1] - t.dropoff[1])
                    detour.append(dd / man)
        rows.append({"family": fam, "free_cells_mean": float(np.mean(free_n)),
                     "corridor_share_mean": float(np.mean(corridor)),
                     "dead_end_share_mean": float(np.mean(dead_end)),
                     "task_path_median": float(np.median(dist)),
                     "task_path_mean": float(np.mean(dist)),
                     "task_detour_median": float(np.median(detour)),
                     "scheduled_tasks": len(dist)})  # fmt: skip
    return rows


SUPERVISOR_KEYS = ("modified_share", "modified_robot_steps", "eligible_robot_steps",
                   "recovery_steps", "policy_stays_nonidle")  # fmt: skip
RECOVERY_KINDS = ("S", "O", "D")


def supervisor_summary(rs: Sequence[Record]) -> dict[str, float]:
    """Mean per episode of the supervisor counters; recoveries started by kind (the record's
    ``recoveries_started`` mapping) and in total."""
    ss = [r["supervisor_stats"] for r in rs]
    out = {k: float(np.mean([x[k] for x in ss])) for k in SUPERVISOR_KEYS}
    for k in RECOVERY_KINDS:
        out[f"recoveries_{k}"] = float(np.mean([x["recoveries_started"].get(k, 0) for x in ss]))
    out["recoveries_total"] = sum(out[f"recoveries_{k}"] for k in RECOVERY_KINDS)
    return out


def concentration(v: Sequence[float]) -> dict[str, float]:
    """How a per-seed count is spread over seeds: mean, median, max, share of the total from the
    five largest seeds, seeds with zero."""
    a = np.sort(np.asarray(v, dtype=float))[::-1]
    tot = float(a.sum())
    return {"mean": float(a.mean()), "median": float(np.median(a)), "max": float(a[0]),
            "top5_share": float(a[:5].sum() / tot) if tot else 0.0,
            "zero_seeds": int((a == 0).sum())}  # fmt: skip


def investigations(
    idx: dict[tuple[str, str, int], Record], sources: dict[str, Any]
) -> dict[str, Any]:
    """Descriptive diagnostics for the findings discussed in the results document. Associations
    only: E7 has no arm that isolates a mechanism (e.g. no R-only / S-only / D-only arm)."""
    from scipy.stats import spearmanr

    from robocoord.core.distance import DistanceOracle

    out: dict[str, Any] = {"supervisor": [], "triggers": [], "concentration": [], "workload": [],
                           "workload_seeds": []}  # fmt: skip
    for fam in FAMILIES:
        for arm in ARM_NAMES:
            rs = [idx[(fam, arm, s)] for s in SEEDS]
            trig: Counter[str] = Counter()
            for r in rs:
                trig.update(r.get("calls_by_trigger") or {})
            if trig:
                per_ep = {k: trig[k] / len(rs) for k in sorted(trig)}
                out["triggers"].append({"family": fam, "arm": arm, **per_ep})
            if rs[0].get("supervisor_stats"):
                out["supervisor"].append({"family": fam, "arm": arm,
                                          **supervisor_summary(rs)})  # fmt: skip
            conf = concentration([r["conflicts_total"] for r in rs])
            out["concentration"].append({"family": fam, "arm": arm, **conf})
        # workload: scheduled pickup → drop-off shortest-path length per robot (online arrivals
        # excluded; approach legs to the pickup excluded) and its rank association with each
        # arm's per-seed completion
        work = []
        for s in SEEDS:
            spec = sources[fam].sample(s)
            o = DistanceOracle(spec.grid)
            work.append(sum(o.distance(t.pickup, t.dropoff) or 0 for t in spec.tasks)
                        / len(spec.robots))  # fmt: skip
        row: dict[str, Any] = {"family": fam, "work_per_robot_mean": float(np.mean(work)),
                               "work_per_robot_max": float(np.max(work))}  # fmt: skip
        for arm in ARM_NAMES:
            comp = [idx[(fam, arm, s)]["completion"] for s in SEEDS]
            rho = spearmanr(work, comp)
            row[f"rho_{arm}"] = float(rho.statistic)
            row[f"rho_p_{arm}"] = float(rho.pvalue)
        out["workload"].append(row)
        for s, w in zip(SEEDS, work, strict=True):
            comps = {f"completion_{x}": idx[(fam, x, s)]["completion"] for x in ARM_NAMES}
            out["workload_seeds"].append({"family": fam, "seed": s, "work_per_robot": w, **comps})
    return out


def per_maze(idx: dict[tuple[str, str, int], Record], maze: Any) -> list[dict[str, Any]]:
    """Maze family per maze map (descriptive): which map each seed drew and how arms fared."""
    rows = []
    by_map: dict[int, list[int]] = defaultdict(list)
    for s in SEEDS:
        by_map[maze.maze_index(s)].append(s)
    for m, seeds in sorted(by_map.items()):
        row: dict[str, Any] = {"map_index": m, "map": maze.pool[m], "seeds": len(seeds)}
        for arm in ARM_NAMES:
            rs = [idx[("e7-maze", arm, s)] for s in seeds]
            row[f"{arm}_completion"] = float(np.mean([r["completion"] for r in rs]))
            row[f"{arm}_conflicts"] = float(np.mean([r["conflicts_total"] for r in rs]))
        rows.append(row)
    return rows


def analyse(records: Path = RECORDS, *, with_sources: bool = True) -> dict[str, Any]:
    recs = load(records)
    idx, info = index(recs)
    rows = comparisons(idx)
    res: dict[str, Any] = {"integrity": info, "comparisons": rows,
                           "sensitivity": sensitivity(rows)}  # fmt: skip
    if with_sources:
        from robocoord.experiments.e7 import e7_sources

        src = e7_sources()
        lb = flow_bounds(idx, src)
        res["descriptive"] = descriptive(idx, lb)
        res["structure"] = structure(src)
        res["per_maze"] = per_maze(idx, src["e7-maze"])
        res["investigations"] = investigations(idx, src)
    else:
        res["descriptive"] = descriptive(idx)
    return res


# ------------------------------------------------------------------ report
def _f(v: Any, nd: int = 3) -> str:
    if v is None:
        return "n/a"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        if v != 0 and abs(v) < 1e-3:
            return f"{v:.1e}"
        return f"{v:.{nd}f}"
    return str(v)


def _table(rows: Sequence[dict[str, Any]], cols: Sequence[str]) -> list[str]:
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join(_f(r.get(c)) for c in cols) + " |" for r in rows]
    return out


def render(a: dict[str, Any]) -> str:
    i = a["integrity"]
    lines = ["# E7 results (generated by `robocoord.experiments.e7_analysis`)", "",
             "Source: `results/final/e7/records.jsonl` (900 episodes; raw, unchanged). Unit = test "
             "seed (one episode per family × arm × seed). Each data family is analysed on its own; "
             "cross-family comparisons are descriptive. CI = 95 % paired bootstrap over the 50 "
             "seeds; p = two-sided Wilcoxon signed-rank (zero differences dropped); Holm within "
             "each data family × comparison family × metric (`holm_m`); r = rank-biserial; "
             f"α = {ALPHA}. Completion = per-episode delivered/released; "
             "`episodes_all_tasks_delivered` counts episodes that delivered every task before the "
             "400-step limit. Flow time is over delivered tasks only.", "",
             "## 1. Integrity", "",
             f"- records {i['records']} / expected {i['expected']}; status {i['status']}",
             f"- missing {len(i['missing'])}; unexpected {len(i['unexpected'])}; not ok "
             f"{len(i['not_ok'])}; duplicates refused at load", ""]  # fmt: skip
    d = a["descriptive"]
    cols = ["family", "arm", "seeds", "completion_mean", "completion_low", "completion_high",
            "completion_pooled", "episodes_all_tasks_delivered", "episodes_at_step_limit",
            "tasks_delivered", "tasks_released", "flow_delivered_only_mean",
            "flow_lb_all_released_mean", "physical_collisions", "conflicts_mean",
            "conflicts_per_100_mean", "wait_ratio_mean", "steps_mean", "wall_s_mean",
            "wall_ms_per_step", "supervisor_modified_share_mean"]  # fmt: skip
    lines += ["## 2. Descriptive, per family and arm", "", *_table(d, cols), "",
              "### 2b. Proposed conflicts by type (mean per episode)", "",
              *_table(d, ["family", "arm", "conf_RRv_mean", "conf_RRs_mean", "conf_ROv_mean",
                          "conf_ROs_mean", "conf_INV_mean", "planner_calls_mean",
                          "deviation_per_100_mean"])]  # fmt: skip
    ccols = ["x", "y", "metric", "direction", "n_pairs", "excluded", "n_nonzero", "mean_x",
             "mean_y", "mean_diff", "low", "high", "median_diff", "wilcoxon_W",
             "wilcoxon_method", "p", "holm_p", "holm_m", "significant", "p_exact",
             "holm_p_exact", "r", "flow_caveat"]  # fmt: skip
    titles = {
        "off": "3. OFF arms vs rule-based (tested; answers the E7 question)",
        "h4": "4. H4 analogue: learned OFF − reference, conflicts (tested)",
        "f1": "5. F1: R+S+D − OFF per learned policy (tested; added family)",
        "f2": "6. F2: forward system (R+S+D) vs rule-based (descriptive; no p-values)",
    }
    for cfam, title in titles.items():
        lines += ["", f"## {title}", ""]
        for fam in FAMILIES:
            rows = [r for r in a["comparisons"] if r["family"] == fam
                    and r["comparison_family"] == cfam]  # fmt: skip
            lines += [f"**{fam}**", "", *_table(rows, ccols), ""]
    lines += ["## 6b. Sensitivity: exact signed-rank p and bootstrap CI vs the primary test", "",
              "Rows (tested families only) where the Holm decision with the exact conditional "
              "signed-rank p (`holm_p_exact`) differs from the primary decision, or where the "
              "primary decision and the paired-bootstrap CI disagree. The primary test is "
              "unchanged; this is reported, not substituted.", ""]  # fmt: skip
    if a.get("sensitivity"):
        lines += _table(a["sensitivity"], list(SENS_KEYS))
    else:
        lines.append("None.")
    lines.append("")
    if "structure" in a:
        lines += ["## 7. Map and task structure (scenario generation only)", "",
                  *_table(a["structure"], ["family", "free_cells_mean", "corridor_share_mean",
                                           "dead_end_share_mean", "task_path_median",
                                           "task_path_mean", "task_detour_median",
                                           "scheduled_tasks"]),
                  "", "## 8. Maze family per maze map (descriptive)", "",
                  *_table(a["per_maze"], ["map_index", "map", "seeds",
                                          *[f"{x}_completion" for x in ARM_NAMES]]),
                  "", *_table(a["per_maze"], ["map_index", "seeds",
                                              *[f"{x}_conflicts" for x in ARM_NAMES]])]  # fmt: skip
    if "investigations" in a:
        inv = a["investigations"]
        trig_cols = sorted({k for r in inv["triggers"] for k in r if k.startswith("T")})
        lines += ["", "## 9. Diagnostics (descriptive associations, not causal)", "",
                  "### 9a. Supervisor activity in the R+S+D arms (mean per episode)", "",
                  *_table(inv["supervisor"], ["family", "arm", *SUPERVISOR_KEYS,
                                              *[f"recoveries_{k}" for k in RECOVERY_KINDS]]),
                  "", "### 9b. Planner calls by trigger (mean per episode)", "",
                  *_table(inv["triggers"], ["family", "arm", *trig_cols]),
                  "", "### 9c. Concentration of proposed conflicts over seeds", "",
                  *_table(inv["concentration"], ["family", "arm", "mean", "median", "max",
                                                 "top5_share", "zero_seeds"]),
                  "", "### 9d. Workload per robot (scheduled pickup → drop-off shortest paths) and "
                  "Spearman ρ with per-seed completion (within family)", "",
                  *_table(inv["workload"], ["family", "work_per_robot_mean", "work_per_robot_max",
                                            *[f"rho_{x}" for x in ARM_NAMES]])]  # fmt: skip
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="E7 analysis (reads records only)")
    ap.add_argument("--records", type=Path, default=RECORDS)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)
    res = analyse(a.records)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "analysis.json").write_text(json.dumps(res, indent=1, default=str) + "\n", "utf-8")
    (a.out / "tables.md").write_text(render(res), "utf-8")
    print(json.dumps(res["integrity"], indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
