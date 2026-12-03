"""E5 analysis (protocol revision 3 §5; statistics of ``05`` §B.3). Reads records, never writes
them.

Sections (each table states its family and whether it is tested or descriptive):

1. **Integrity:** expected vs recorded tasks per arm, status counts (``ok`` / ``timeout`` /
   ``error``, listed), missing tasks, instance-hash pairing, physical collisions.
2. **Descriptive (E5-OFF):** per controller family × planner × allocator × dynamics, pooled over
   the family's policies: completion = Σ delivered / Σ released; mean flow time; proposed
   conflicts per episode (all, robot–robot, robot–obstacle); conflicts per 100 robot-steps.
3. **Per-policy paired comparisons (E5-OFF, tested):** each learned policy − baseline and
   − reference, per planner, paired over (allocator, dynamics, seed); paired bootstrap 95 % CI,
   Wilcoxon, **Holm within each metric family**, rank-biserial r.
4. **Algorithm level (E5-OFF, descriptive):** two-level bootstrap (training seeds resampled per
   algorithm, instances shared; :func:`robocoord.marl.devcompare.algorithm_bootstrap`), no p-values.
5. **H4** (full dynamics, E5-OFF): learned − reference, proposed conflicts. Blocked moves are not
   in ``run_episode`` records, so the blocked-move part of H4 is **not measured** here.
6. **H6 shield ablation:** predictive − off per policy (full, A\\*, auction), Holm per metric.
7. **Family F1:** R+S+D − OFF per learned policy on A\\* (test-seed replication of Phase 6 H-L2),
   Holm per metric. **F2:** forward system vs baseline / reference, two-level bootstrap only.
8. **Planner and allocator contrasts (E5-OFF, descriptive):** A\\* − RRT\\* and auction −
   sequential, paired bootstrap CI only.

Every estimate comes from stored records; nothing is extrapolated.

**Statistical unit (corrected 2026-12-01 after the E5 audit; ``05`` §B.3 "resample seeds").** The
three dynamics levels of one test seed share the map and the scheduled tasks, and both allocators
run on the same instance, so the independent unit is the **test seed** (50). Primary inference:
CI = cluster bootstrap over seeds (10 000 resamples, every pair of a resampled seed kept; point
estimate = mean over all pairs); p = two-sided Wilcoxon on the per-seed mean differences; Holm
within each metric family (family size ``holm_m`` reported); r = rank-biserial of the seed means.
The episode-pair analysis (bootstrap and Wilcoxon over all pairs as if independent) is kept as a
labelled sensitivity analysis (``*_ep`` columns), with every change of significance listed.

**Flow time** is ``flow time, delivered tasks only``: the mean of (completion − release) over the
tasks an episode delivered; undelivered tasks do not enter it and an episode with no delivery has
none. It is reported next to a **lower bound over all released tasks** (each undelivered task
counted at ``t_end − release``, the undelivered tasks assumed to be the latest released, online
arrivals at their latest possible release ``until``). A flow-time comparison is flagged as not
interpretable on its own when either side's pooled completion is below 0.95.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from robocoord.experiments.stats import (
    Estimate,
    holm,
    paired_bootstrap,
    rank_biserial,
    wilcoxon_p,
)
from robocoord.marl.devcompare import algorithm_bootstrap

Record = dict[str, Any]
Key = tuple[str, str, str, int]  # (planner, allocator, level, seed)
LEARNED = ("madql", "mappo", "ippo")
EXPECTED = {"off-rule": 1_200, "off-learned": 5_400, "rsd": 2_700, "shield": 450}
N_BOOT = 10_000
FLOW = "flow_time_delivered_only"
FLOW_LB = "flow_time_lb_all_released"
FLOW_COMPLETION_MIN = 0.95  # below this, a flow-time comparison is flagged (conditional metric)
ALPHA = 0.05


# ------------------------------------------------------------------ seed-level statistics
def seed_means(d: Sequence[float], seeds: Sequence[int]) -> tuple[list[int], np.ndarray]:
    """Mean paired difference per test seed (the independent unit)."""
    acc: dict[int, list[float]] = defaultdict(list)
    for v, s in zip(d, seeds, strict=True):
        acc[s].append(float(v))
    ids = sorted(acc)
    return ids, np.array([np.mean(acc[s]) for s in ids])


def cluster_bootstrap(
    d: Sequence[float], seeds: Sequence[int], *, n_boot: int = N_BOOT, seed: int = 0
) -> Estimate:
    """Mean of all paired differences with a percentile CI that resamples **seeds** (clusters):
    each replicate draws seeds with replacement and keeps every pair of each drawn seed. ``n`` of
    the result is the number of seeds."""
    a = np.asarray(d, dtype=np.float64)
    if a.size == 0:
        return Estimate(float("nan"), float("nan"), float("nan"), 0)
    ids = sorted(set(seeds))
    pos = {s: i for i, s in enumerate(ids)}
    sums, cnt = np.zeros(len(ids)), np.zeros(len(ids))
    for v, s in zip(a, seeds, strict=True):
        sums[pos[s]] += v
        cnt[pos[s]] += 1
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(ids), size=(n_boot, len(ids)))
    boots = sums[pick].sum(axis=1) / cnt[pick].sum(axis=1)
    lo, hi = np.quantile(boots, [0.025, 0.975])
    return Estimate(float(a.mean()), float(lo), float(hi), len(ids))


def algorithm_bootstrap_seeds(
    x: Sequence[Sequence[float]],
    y: Sequence[Sequence[float]],
    seeds: Sequence[int],
    *,
    n_boot: int = N_BOOT,
    seed: int = 0,
) -> dict[str, float]:
    """Two-level bootstrap of algorithm X − Y (``05`` §B.3) with **test seeds** as the instance
    unit: each replicate resamples the seeds once (shared by both algorithms, so the pairing is
    kept; every instance of a drawn seed is kept) and each algorithm's training seeds
    independently. ``x[p][i]``: policy ``p`` on instance ``i``; ``seeds[i]``: its test seed."""
    ax, ay = np.asarray(x, dtype=np.float64), np.asarray(y, dtype=np.float64)
    ids = sorted(set(seeds))
    member = np.zeros((len(ids), len(seeds)))
    for i, s in enumerate(seeds):
        member[ids.index(s), i] = 1.0
    sx, sy = ax @ member.T, ay @ member.T  # (policies, seeds) sums
    cnt = member.sum(axis=1)
    rng = np.random.default_rng(seed)
    w = np.stack([np.bincount(rng.integers(0, len(ids), len(ids)), minlength=len(ids))
                  for _ in range(n_boot)]).astype(np.float64)  # fmt: skip
    px = rng.integers(0, ax.shape[0], size=(n_boot, ax.shape[0]))
    py = rng.integers(0, ay.shape[0], size=(n_boot, ay.shape[0]))
    den = w @ cnt
    bx = (sx[px].sum(axis=1) * w).sum(axis=1) / (ax.shape[0] * den)
    by = (sy[py].sum(axis=1) * w).sum(axis=1) / (ay.shape[0] * den)
    lo, hi = np.quantile(bx - by, [0.025, 0.975])
    return {"mean": float(ax.mean() - ay.mean()), "low": float(lo), "high": float(hi)}


# ------------------------------------------------------------------ flow-time lower bound
def flow_lower_bound(r: Record, scheduled_releases: Sequence[int], until: int) -> float | None:
    """Lower bound of the mean flow time over **all released** tasks of one episode: delivered
    tasks at their recorded flow, each undelivered task at ``t_end − release`` with the
    undelivered tasks taken to be the latest released (minimises the bound) and online arrivals
    at their latest possible release ``min(until, t_end − 1)``."""
    released, delivered = int(r["released"]), int(r["delivered"])
    if released == 0:
        return None
    t_end = int(r["steps"])
    sched = sorted(x for x in scheduled_releases if x < t_end)
    n_arr = released - len(sched)
    if n_arr < 0:
        raise ValueError(f"record releases fewer tasks than scheduled: {r.get('key')}")
    rels = sorted(sched + [min(until, t_end - 1)] * n_arr)
    u = released - delivered
    censored = sum(t_end - x for x in rels[len(rels) - u :]) if u else 0
    flow = r.get("mean_flow_time")
    return ((float(flow) if flow is not None else 0.0) * delivered + censored) / released


def with_flow_bound(recs: Sequence[Record]) -> list[Record]:
    """In-memory copies with ``flow_time_lb_all_released`` (the record file is never written).
    Scenario generation only (deterministic; no episode is run)."""
    from robocoord.marl.scenarios import LEVELS

    cache: dict[tuple[str, int], tuple[list[int], int]] = {}
    out = []
    for r in recs:
        lb = None
        if r.get("status") == "ok" and r.get("level") in LEVELS:
            k = (str(r["level"]), int(r["seed"]))
            if k not in cache:
                spec = LEVELS[k[0]].sample(k[1])
                cache[k] = ([t.release for t in spec.tasks], int(spec.arrivals.until))
            lb = flow_lower_bound(r, *cache[k])
        out.append({**r, FLOW_LB: lb})
    return out


# ------------------------------------------------------------------ record helpers
def family(r: Record) -> str:
    return str(r["label"]).split("-")[0]


def arm(r: Record) -> str:
    if r.get("supervisor_mode", "off") != "off":
        return "rsd"
    if r.get("shield", "off") != "off":
        return "shield"
    return "off-learned" if family(r) in LEARNED else "off-rule"


def key(r: Record) -> Key:
    return (str(r["planner"]), str(r["allocator"]), str(r["level"]), int(r["seed"]))


def _conf(r: Record, kinds: Iterable[str]) -> float:
    c = r.get("conflicts") or {}
    return float(sum(int(c.get(k, 0)) for k in kinds))


METRICS: dict[str, Callable[[Record], float | None]] = {
    "completion": lambda r: r.get("completion"),
    FLOW: lambda r: r.get("mean_flow_time"),
    FLOW_LB: lambda r: r.get(FLOW_LB),
    "conflicts_total": lambda r: r.get("conflicts_total"),
    "ro_conflicts": lambda r: _conf(r, ("ROv", "ROs")),
    "rr_conflicts": lambda r: _conf(r, ("RRv", "RRs")),
    "conflicts_per_100": lambda r: r.get("conflicts_per_100"),
    "wait_ratio": lambda r: r.get("wait_ratio"),
}


def load(path: Path) -> list[Record]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def _index(recs: Iterable[Record]) -> dict[str, dict[Key, Record]]:
    out: dict[str, dict[Key, Record]] = defaultdict(dict)
    for r in recs:
        out[str(r["label"])][key(r)] = r
    return out


def _pairs(a: dict[Key, Record], b: dict[Key, Record], metric: str,
           keep: Callable[[Key], bool],
           ) -> tuple[list[float], list[float], int, list[Key]]:  # fmt: skip
    f = METRICS[metric]
    x, y, excluded, keys = [], [], 0, []
    for k in sorted(k for k in a if k in b and keep(k)):
        va, vb = f(a[k]), f(b[k])
        if va is None or vb is None:
            excluded += 1
            continue
        x.append(float(va))
        y.append(float(vb))
        keys.append(k)
    return x, y, excluded, keys


def _completion(rs: Iterable[Record]) -> float | None:
    rs = list(rs)
    rel = sum(int(r["released"]) for r in rs)
    return sum(int(r["delivered"]) for r in rs) / rel if rel else None


def _flow_caveat(metric: str, ca: float | None, cb: float | None) -> str:
    """Flag a delivered-only flow-time comparison whose sides deliver unequal task subsets."""
    if metric != FLOW or ca is None or cb is None or min(ca, cb) >= FLOW_COMPLETION_MIN:
        return ""
    return (f"not interpretable alone: delivered-only, completion {ca:.2f} vs {cb:.2f}; "
            "see the all-released lower bound")  # fmt: skip


def _stat_row(x: Sequence[float], y: Sequence[float], keys: Sequence[Key]) -> dict[str, Any]:
    """Primary (seed-clustered) and sensitivity (episode-pair) statistics of x − y."""
    d = [a - b for a, b in zip(x, y, strict=True)]
    seeds = [k[3] for k in keys]
    _, sm = seed_means(d, seeds)
    cl = cluster_bootstrap(d, seeds)
    ep = paired_bootstrap(x, y, n_boot=N_BOOT)
    sml, zero = sm.tolist(), [0.0] * len(sm)
    return {"n_seeds": cl.n, "n_pairs": len(d), "mean_diff": cl.value, "low": cl.low,
            "high": cl.high, "p": wilcoxon_p(sml, zero), "r": rank_biserial(sml, zero),
            "low_ep": ep.low, "high_ep": ep.high, "p_ep": wilcoxon_p(x, y),
            "r_ep": rank_biserial(x, y)}  # fmt: skip


def _on_planner(pl: str) -> Callable[[Key], bool]:
    return lambda k: k[0] == pl


def _on_planner_full(pl: str) -> Callable[[Key], bool]:
    return lambda k: k[0] == pl and k[2] == "full"


def _swap_planner(k: Key) -> Key:
    return ("rrtstar", k[1], k[2], k[3])


def _swap_allocator(k: Key) -> Key:
    return (k[0], "sequential", k[2], k[3])


# ------------------------------------------------------------------ sections
def integrity(recs: Sequence[Record], expected_keys: set[str] | None = None) -> dict[str, Any]:
    by_arm: dict[str, Counter[str]] = defaultdict(Counter)
    for r in recs:
        by_arm[arm(r) if r.get("status") == "ok" else _arm_of_failed(r)][r["status"]] += 1
    from robocoord.experiments.final_eval import pairing_errors

    out: dict[str, Any] = {
        "records": len(recs),
        "by_arm": {a: dict(c) | {"expected": EXPECTED.get(a)} for a, c in sorted(by_arm.items())},
        "not_ok": [
            {
                k: r.get(k)
                for k in ("label", "planner", "allocator", "level", "seed", "status", "detail")
            }
            for r in recs
            if r.get("status") != "ok"
        ],
        "pairing_errors": pairing_errors(recs),
        "physical_collisions": int(sum(int(r.get("physical_collisions") or 0) for r in recs)),
        "duplicate_keys": len(recs) - len({r["key"] for r in recs}),
        "resolver_config": _resolver_config(recs),
    }
    if expected_keys is not None:
        out["missing_tasks"] = len(expected_keys - {r["key"] for r in recs})
    return out


def _resolver_config(recs: Sequence[Record]) -> list[dict[str, Any]]:
    """Deadlock-resolver / supervisor / shield configuration per arm × family, as recorded."""
    c: Counter[tuple[str, str, bool, str, str]] = Counter()
    for r in recs:
        if r.get("status") == "ok":
            c[(arm(r), family(r), bool(r.get("deadlock")), str(r.get("supervisor_mode", "off")),
               str(r.get("shield", "off")))] += 1  # fmt: skip
    return [{"arm": a, "family": f, "resolver": "on" if d else "off", "supervisor": s,
             "shield": sh, "episodes": n} for (a, f, d, s, sh), n in sorted(c.items())]  # fmt: skip


def _arm_of_failed(r: Record) -> str:
    task = json.loads(r["key"])
    if task.get("supervisor", "off") != "off":
        return "rsd"
    if task.get("shield", "off") != "off":
        return "shield"
    return "off-learned" if task["controller"] in ("madql", "ppo") else "off-rule"


def descriptive(recs: Sequence[Record]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, str, str, str], list[Record]] = defaultdict(list)
    for r in recs:
        if r.get("status") == "ok":
            groups[(arm(r), family(r), r["planner"], r["allocator"], r["level"])].append(r)
    rows = []
    for (a, fam, pl, al, lv), rs in sorted(groups.items()):
        rel = sum(int(r["released"]) for r in rs)
        flows = [float(r["mean_flow_time"]) for r in rs if r.get("mean_flow_time") is not None]
        bounds = [float(r[FLOW_LB]) for r in rs if r.get(FLOW_LB) is not None]
        rows.append({
            "arm": a, "family": fam, "planner": pl, "allocator": al, "level": lv,
            "episodes": len(rs),
            "completion": sum(int(r["delivered"]) for r in rs) / rel if rel else None,
            "truncated": sum(not r["terminated"] for r in rs),
            FLOW: float(np.mean(flows)) if flows else None,
            "flow_episodes": len(flows),
            FLOW_LB: float(np.mean(bounds)) if bounds else None,
            "conflicts_per_episode": float(np.mean([r["conflicts_total"] for r in rs])),
            "rr_per_episode": float(np.mean([METRICS["rr_conflicts"](r) for r in rs])),
            "ro_per_episode": float(np.mean([METRICS["ro_conflicts"](r) for r in rs])),
            "conflicts_per_100": float(np.mean([r["conflicts_per_100"] for r in rs])),
            "terminated_share": float(np.mean([bool(r["terminated"]) for r in rs])),
        })  # fmt: skip
    return rows


def _tested_rows(specs: list[dict[str, Any]], idx: dict[str, dict[Key, Record]],
                 metrics: Sequence[str]) -> list[dict[str, Any]]:  # fmt: skip
    """One Holm family per metric over all ``specs`` (each: a, b, keep, extra labels). Primary
    columns are seed-level; ``*_ep`` columns are the episode-pair sensitivity analysis, with its
    own Holm adjustment over the same family."""
    rows: list[dict[str, Any]] = []
    for metric in metrics:
        fam: list[dict[str, Any]] = []
        for s in specs:
            x, y, excl, keys = _pairs(idx[s["a"]], idx[s["b"]], metric, s["keep"])
            if not x:
                continue
            ca = _completion(idx[s["a"]][k] for k in keys)
            cb = _completion(idx[s["b"]][k] for k in keys)
            fam.append({**s["labels"], "metric": metric, "excluded": excl, **_stat_row(x, y, keys),
                        "caveat": _flow_caveat(metric, ca, cb)})  # fmt: skip
        for row, ph, pe in zip(fam, holm([f["p"] for f in fam]), holm([f["p_ep"] for f in fam]),
                               strict=True):  # fmt: skip
            row.update(holm_p=ph, holm_p_ep=pe, holm_m=len(fam))
        rows += fam
    return rows


def per_policy(idx: dict[str, dict[Key, Record]], off: set[str]) -> list[dict[str, Any]]:
    specs = [{"a": p, "b": c, "keep": _on_planner(pl),
              "labels": {"policy": p, "vs": c, "planner": pl}}
             for p in sorted(off) if p.split("-")[0] in LEARNED
             for c in ("baseline", "reference") for pl in ("astar", "rrtstar")]  # fmt: skip
    return _tested_rows(specs, idx, ("completion", FLOW, "conflicts_total"))


def descriptive_pairs(specs: list[dict[str, Any]], idx: dict[str, dict[Key, Record]],
                      metric: str) -> list[dict[str, Any]]:  # fmt: skip
    """Paired x − y with a seed-clustered CI only (no p-value): for bounds and contrasts."""
    rows = []
    for s in specs:
        x, y, excl, keys = _pairs(idx[s["a"]], idx[s["b"]], metric, s["keep"])
        if x:
            st = _stat_row(x, y, keys)
            rows.append({**s["labels"], "metric": metric, "excluded": excl,
                         **{k: st[k] for k in ("n_seeds", "n_pairs", "mean_diff", "low", "high",
                                               "low_ep", "high_ep")}})  # fmt: skip
    return rows


def algorithm_level(
    idx: dict[str, dict[Key, Record]],
    labels: Sequence[str],
    planners: Sequence[str] = ("astar", "rrtstar"),
) -> list[dict[str, Any]]:
    """Primary: two-level bootstrap with test seeds as the instance unit; ``low_inst`` /
    ``high_inst``: the original instance-level bootstrap (sensitivity)."""
    algos: dict[str, list[str]] = defaultdict(list)
    for lab in labels:
        algos[lab.split("-")[0]].append(lab)
    names = [a for a in (*LEARNED, "baseline", "reference") if a in algos]
    pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1 :] if a in LEARNED]
    rows = []
    for metric in ("completion", FLOW, "conflicts_total"):
        f = METRICS[metric]
        for pl in planners:
            for a, b in pairs:
                pols = algos[a] + algos[b]
                common = set.intersection(*({k for k in idx[p] if k[0] == pl} for p in pols))
                keys = sorted(k for k in common if all(f(idx[p][k]) is not None for p in pols))
                if not keys:
                    continue
                x = [[float(f(idx[p][k])) for k in keys] for p in algos[a]]  # type: ignore[arg-type]
                y = [[float(f(idx[p][k])) for k in keys] for p in algos[b]]  # type: ignore[arg-type]
                inst = algorithm_bootstrap(x, y)
                prim = algorithm_bootstrap_seeds(x, y, [k[3] for k in keys])
                ca = _completion(idx[p][k] for p in algos[a] for k in keys)
                cb = _completion(idx[p][k] for p in algos[b] for k in keys)
                rows.append({"metric": metric, "planner": pl, "a": a, "b": b,
                             "instances": len(keys), "seeds": len({k[3] for k in keys}),
                             **prim, "low_inst": inst["low"], "high_inst": inst["high"],
                             "caveat": _flow_caveat(metric, ca, cb)})  # fmt: skip
    return rows


def analyse(recs: Sequence[Record], expected_keys: set[str] | None = None) -> dict[str, Any]:
    recs = with_flow_bound(recs)
    ok = [r for r in recs if r.get("status") == "ok"]
    by_arm: dict[str, list[Record]] = defaultdict(list)
    for r in ok:
        by_arm[arm(r)].append(r)
    off = by_arm["off-rule"] + by_arm["off-learned"]
    idx_off = _index(off)
    learned_off = sorted(lab for lab in idx_off if lab.split("-")[0] in LEARNED)
    out: dict[str, Any] = {
        "integrity": integrity(recs, expected_keys),
        "descriptive": descriptive(ok),
        "per_policy": per_policy(idx_off, set(idx_off)),
        "algorithm_level": algorithm_level(idx_off, sorted(idx_off)),
    }
    # H4: learned − reference on the full dynamics level (dense dynamic scenarios)
    out["h4"] = _tested_rows(
        [{"a": p, "b": "reference", "keep": _on_planner_full(pl),
          "labels": {"policy": p, "planner": pl}}
         for p in learned_off for pl in ("astar", "rrtstar")],
        idx_off, ("conflicts_total", "conflicts_per_100"))  # fmt: skip
    # H6: predictive − off (full, A*, auction)
    idx_sh = _index(by_arm["shield"])
    both = {lab: {**idx_off.get(lab, {})} for lab in idx_sh}
    idx_h6 = {**{f"{lab}|shield": v for lab, v in idx_sh.items()},
              **{f"{lab}|off": v for lab, v in both.items()}}  # fmt: skip
    out["h6"] = _tested_rows(
        [{"a": f"{lab}|shield", "b": f"{lab}|off",
          "keep": lambda k: k[0] == "astar" and k[1] == "auction" and k[2] == "full",
          "labels": {"policy": lab}} for lab in sorted(idx_sh)],
        idx_h6, ("ro_conflicts", "wait_ratio", "completion"))  # fmt: skip
    # F1: R+S+D − OFF per policy on A*
    idx_rsd = _index(by_arm["rsd"])
    idx_f1 = {**{f"{lab}|rsd": v for lab, v in idx_rsd.items()},
              **{f"{lab}|off": idx_off.get(lab, {}) for lab in idx_rsd}}  # fmt: skip
    out["f1"] = _tested_rows(
        [{"a": f"{lab}|rsd", "b": f"{lab}|off", "keep": lambda k: k[0] == "astar",
          "labels": {"policy": lab}} for lab in sorted(idx_rsd)],
        idx_f1, ("completion", FLOW, "ro_conflicts"))  # fmt: skip
    # F2: forward system (R+S+D learned) vs the rule-based controllers on A*, descriptive
    idx_f2: dict[str, dict[Key, Record]] = dict(idx_rsd)
    idx_f2.update({c: idx_off[c] for c in ("baseline", "reference") if c in idx_off})
    out["f2"] = algorithm_level(idx_f2, sorted(idx_f2), planners=("astar",))
    # Flow time over all released tasks (lower bound; descriptive, seed-clustered CI only)
    out["flow_lb"] = descriptive_pairs(
        [{"a": f"{lab}|rsd", "b": f"{lab}|off", "keep": lambda k: k[0] == "astar",
          "labels": {"comparison": "F1: R+S+D − OFF (A*)", "policy": lab, "planner": "astar"}}
         for lab in sorted(idx_rsd)], idx_f1, FLOW_LB)  # fmt: skip
    out["flow_lb"] += descriptive_pairs(
        [{"a": p, "b": "baseline", "keep": _on_planner(pl),
          "labels": {"comparison": "OFF: policy − baseline", "policy": p, "planner": pl}}
         for p in learned_off for pl in ("astar", "rrtstar")], idx_off, FLOW_LB)  # fmt: skip
    # Planner / allocator contrasts (descriptive, seed-clustered CI only)
    contrasts = []
    for lab in sorted(idx_off):
        recs_l = idx_off[lab]
        swaps: list[tuple[str, Callable[[Key], Key]]] = [
            ("astar - rrtstar", _swap_planner),
            ("auction - sequential", _swap_allocator),
        ]
        for name, swap in swaps:
            first = "astar" if name.startswith("astar") else "auction"
            for metric in ("completion", FLOW, "conflicts_total"):
                f = METRICS[metric]
                x, y, keys = [], [], []
                for k, r in sorted(recs_l.items()):
                    if first not in k:
                        continue
                    other = recs_l.get(swap(k))
                    if other is None or f(r) is None or f(other) is None:
                        continue
                    x.append(float(f(r)))  # type: ignore[arg-type]
                    y.append(float(f(other)))  # type: ignore[arg-type]
                    keys.append(k)
                if x:
                    st = _stat_row(x, y, keys)
                    ca = _completion(recs_l[k] for k in keys)
                    cb = _completion(recs_l[swap(k)] for k in keys)
                    contrasts.append({"label": lab, "contrast": name, "metric": metric,
                                      **{c: st[c] for c in ("n_seeds", "n_pairs", "mean_diff",
                                                            "low", "high", "low_ep", "high_ep")},
                                      "caveat": _flow_caveat(metric, ca, cb)})  # fmt: skip
    out["contrasts"] = contrasts
    out["significance_changes"] = significance_changes(out)
    return out


TESTED = ("per_policy", "h4", "h6", "f1")


def significance_changes(a: dict[str, Any]) -> list[dict[str, Any]]:
    """Tests whose Holm decision (α = 0.05) or CI-excludes-0 decision differs between the
    primary (seed-level) and the sensitivity (episode-pair) analysis."""
    out = []
    for fam in TESTED:
        for r in a[fam]:
            prim, sens = r["holm_p"] < ALPHA, r["holm_p_ep"] < ALPHA
            ci_p = r["low"] > 0 or r["high"] < 0
            ci_s = r["low_ep"] > 0 or r["high_ep"] < 0
            if prim != sens or ci_p != ci_s:
                lab = " / ".join(str(r[k]) for k in ("policy", "vs", "planner") if k in r)
                out.append({"family": fam, "test": lab, "metric": r["metric"],
                            "holm_p": r["holm_p"], "holm_p_ep": r["holm_p_ep"],
                            "ci": f"[{_f(r['low'])}, {_f(r['high'])}]",
                            "ci_ep": f"[{_f(r['low_ep'])}, {_f(r['high_ep'])}]"})  # fmt: skip
    return out


# ------------------------------------------------------------------ report
def _f(v: Any, nd: int = 3) -> str:
    if v is None:
        return "n/a"
    if isinstance(v, float):
        return f"{v:.{nd}f}" if abs(v) >= 1e-3 or v == 0 else f"{v:.1e}"
    return str(v)


def _table(rows: Sequence[dict[str, Any]], cols: Sequence[str]) -> list[str]:
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join(_f(r.get(c)) for c in cols) + " |" for r in rows]
    return out


def _fam(rows: Sequence[dict[str, Any]]) -> str:
    sizes = sorted({int(r["holm_m"]) for r in rows})
    return "Holm per metric, family size " + "/".join(map(str, sizes)) if sizes else "no tests"


def _trunc_full(a: dict[str, Any]) -> str:
    acc: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for r in a["descriptive"]:
        if r["arm"].startswith("off") and r["level"] == "full":
            acc[r["family"]][0] += int(r["truncated"])
            acc[r["family"]][1] += int(r["episodes"])
    return ", ".join(f"{f} {100 * t / n:.1f} %" for f, (t, n) in sorted(acc.items()) if n)


def render(a: dict[str, Any]) -> str:
    i = a["integrity"]
    lines = ["# E5 results (generated by `robocoord.experiments.final_analysis`)", "",
             "All values are measured from the stored records, except that the "
             "all-released-task flow-time "
             "lower bound also uses scheduled release times regenerated from the scenario "
             "generator "
             "(deterministic; no episode is run). CI = 95 % percentile bootstrap.",
             "",
             "**Primary statistical unit: the test seed (50).** The three dynamics levels of a "
             "seed share the map and the scheduled tasks and both allocators share the instance, "
             "so CIs resample seeds (cluster bootstrap, 10 000 resamples, all pairs of a drawn "
             "seed kept), p-values are two-sided Wilcoxon tests on the per-seed mean "
             "differences, and Holm is applied within each metric family (`holm_m` = family "
             "size). `n_seeds` / `n_pairs` give both counts. The episode-pair analysis of the "
             "first version is kept as a sensitivity analysis (§9, `*_ep` columns).",
             "",
             f"**Flow time = `{FLOW}`:** mean (completion − release) over *delivered tasks "
             "only*; undelivered tasks do not enter it and an episode with no delivery has no "
             "value (`excluded`). It is conditional on delivery, so it is not comparable between "
             "arms that deliver different task subsets. `"
             f"{FLOW_LB}` is a lower bound over all released tasks (undelivered tasks counted "
             "at t_end − release, taken as the latest released; online arrivals at their latest "
             f"possible release). `caveat` marks flow-time comparisons with a side whose pooled "
             f"completion is below {FLOW_COMPLETION_MIN}: they are not interpretable on their "
             "own (§8).",
             "", "## 1. Integrity", "",
             f"- records: {i['records']}; duplicate keys: {i['duplicate_keys']}; "
             f"missing tasks: {i.get('missing_tasks', 'not checked')}",
             f"- pairing errors (instance hash): {len(i['pairing_errors'])}",
             f"- physical collisions: {i['physical_collisions']}",
             f"- not ok: {len(i['not_ok'])}", ""]  # fmt: skip
    for arm_name, c in i["by_arm"].items():
        lines.append(f"- {arm_name}: {c}")
    if i["not_ok"]:
        lines += ["", *_table(i["not_ok"], ["label", "planner", "allocator", "level", "seed",
                                            "status", "detail"])]  # fmt: skip
    lines += ["", "Resolver / supervisor / shield configuration as recorded:", "",
              *_table(i["resolver_config"], ["arm", "family", "resolver", "supervisor",
                                             "shield", "episodes"])]  # fmt: skip
    lines += ["", "## 2. Descriptive (pooled over each family's policies)", "",
              *_table(a["descriptive"], ["arm", "family", "planner", "allocator", "level",
                                         "episodes", "completion", "truncated", FLOW,
                                         "flow_episodes", FLOW_LB, "conflicts_per_episode",
                                         "rr_per_episode", "ro_per_episode",
                                         "conflicts_per_100", "terminated_share"])]  # fmt: skip
    cols = ["metric", "n_seeds", "n_pairs", "excluded", "mean_diff", "low", "high", "p",
            "holm_p", "holm_m", "r", "caveat"]  # fmt: skip
    alg = ["metric", "planner", "a", "b", "seeds", "instances", "mean", "low", "high", "caveat"]
    lines += ["", "## 3. Per-policy paired comparisons (E5-OFF; seed level; "
              f"{_fam(a['per_policy'])})", "",
              *_table(a["per_policy"], ["policy", "vs", "planner", *cols]),
              "", "## 4. Algorithm level (E5-OFF; two-level bootstrap over test seeds and "
              "training seeds, no p-values)", "",
              *_table(a["algorithm_level"], alg)]  # fmt: skip
    lines += ["", f"## 5. H4: learned − reference, full dynamics (seed level; {_fam(a['h4'])})", "",
              "- **Configuration (verified from the records):** the reference follower and the "
              "learned controllers in E5-OFF both run with the deadlock resolver **off** and "
              "endpoint recovery on, so this comparison is resolver-matched. "
              "The engine's arbiter runs "
              "for every controller and resolves each proposed conflict before motion "
              "(physical collisions: 0), so the counts are proposed conflicts, not collisions. "
              "What differs is the "
              "controller: the reference follower executes the coordinator's suggested action "
              "and waits only when it has no plan or the move is masked; the learned policies "
              "react to their neighbourhood. The rule-based baseline (§3) runs with the resolver "
              "**on**, so §3's baseline comparisons are not resolver-matched.",
              "- **Measured:** proposed (arbitrated) conflicts per episode and per 100 "
              "robot-steps. **Not measured:** the blocked-move part of H4 (blocked moves are not "
              "in the `run_episode` records), so H4 is assessed on its conflict part only.",
              "- **Interpretation:** a lower conflict count is not by itself better coordination. "
              f"Episode length differs (step-limit share on the full level: {_trunc_full(a)}), "
              "which the per-100-robot-steps rate corrects; MADQL's "
              "low count comes with lower completion than the reference (§2).",
              "- **Suggested wording:** \"With the resolver off in both arms, every learned "
              "policy proposed fewer conflicts than the reference plan follower on the "
              "full-dynamics level, per episode and per 100 robot-steps. This supports the "
              "conflict part of H4; the blocked-move part was not measured. For MADQL the "
              "reduction coincides with lower completion, so it does not indicate better "
              "coordination.\"", "",
              *_table(a["h4"], ["policy", "planner", *cols])]  # fmt: skip
    for title, k, lead in (
        ("6. H6: predictive shield − off (full, A*, auction; 1 pair per seed; "
         f"{_fam(a['h6'])})", "h6", ["policy"]),
        (f"7. F1: R+S+D − OFF on A* (seed level; {_fam(a['f1'])}). R+S+D switches on "
         "the supervisor and the deadlock resolver together; E5 cannot separate them", "f1",
         ["policy"]),
    ):  # fmt: skip
        lines += ["", f"## {title}", "", *_table(a[k], [*lead, *cols])]
    lines += ["", "## 7b. F2: forward system (R+S+D) vs rule-based, A* (descriptive; two-level "
              "bootstrap over test seeds)", "", *_table(a["f2"], alg),
              "", "## 8. Flow time over all released tasks: lower bound (descriptive; "
              "seed-clustered CI, no p-values)", "",
              "A difference of two lower bounds is not itself a bound. Where one side delivers "
              "almost every task (completion ≥ 0.99) its bound is close to its true value, so "
              "the row shows how much of the gap the delivered-only metric hides.", "",
              *_table(a["flow_lb"], ["comparison", "policy", "planner", "n_seeds", "n_pairs",
                                     "excluded", "mean_diff", "low", "high"]),
              "", "## 9. Sensitivity: episode-pair analysis (first version's unit)", "",
              "Every tested row above also carries `low_ep`, `high_ep`, `p_ep`, `holm_p_ep` "
              "(bootstrap and Wilcoxon over all pairs as if independent; same Holm families) in "
              "`analysis.json`. Tests whose decision differs between the two analyses "
              "(Holm α = 0.05, or CI excluding 0):", ""]  # fmt: skip
    if a["significance_changes"]:
        lines += _table(a["significance_changes"], ["family", "test", "metric", "holm_p",
                                                    "holm_p_ep", "ci", "ci_ep"])  # fmt: skip
    else:
        lines.append("- none")
    lines += ["", "## 10. Planner and allocator contrasts (E5-OFF; seed-clustered CI, untested)",
              "", *_table(a["contrasts"], ["label", "contrast", "metric", "n_seeds", "n_pairs",
                                           "mean_diff", "low", "high", "low_ep", "high_ep",
                                           "caveat"])]  # fmt: skip
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="E5 analysis (reads records only)")
    ap.add_argument("records", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--no-expected", action="store_true", help="skip the missing-task check")
    a = ap.parse_args(argv)
    expected = None
    if not a.no_expected:
        from robocoord.experiments.final_eval import task_key
        from robocoord.experiments.final_tasks import e5_tasks

        expected = {task_key(t) for arm_tasks in e5_tasks().values() for t in arm_tasks}
    res = analyse(load(a.records), expected)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "analysis.json").write_text(json.dumps(res, indent=1, default=str), "utf-8")
    (a.out / "tables.md").write_text(render(res), "utf-8")
    print(json.dumps(res["integrity"] | {"not_ok": len(res["integrity"]["not_ok"])}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
