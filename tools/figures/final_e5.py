"""E5 figures (Issue 8 final evaluation), computed from the stored E5 records only.

Inputs (read only): ``results/final/e5/records.jsonl`` and the tested contrasts in
``results/final/e5/analysis/analysis.json`` (written by ``robocoord.experiments.final_analysis``).
Output: one SVG and one CSV per figure, plus ``SOURCES.md`` (inputs with SHA-256).

Usage (from the repository root)::

    python tools/figures/final_e5.py --out results/final/e5/figures

Uncertainty: 95 % percentile cluster bootstrap over the 50 **test seeds** (the independent unit:
the levels of a seed share map and scheduled tasks; 2 000 resamples, seed 0; every episode of a
drawn seed kept). Pooled completion = Σ delivered / Σ released over the resampled seeds. Flow time
is "flow time, delivered tasks only", shown with its lower bound over all released tasks
(``final_analysis.with_flow_bound``). Per-policy contrasts are copied from the analysis
(seed-level primary statistics; Holm-adjusted p-values stay in the tables).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from svgplot import AXIS, NEUTRAL, SERIES, Axes, Figure

from robocoord.experiments.final_analysis import FLOW_LB, with_flow_bound

N_BOOT = 2000
FAMILIES = ("baseline", "reference", "madql", "mappo", "ippo")
NAME = {"baseline": "Baseline", "reference": "Reference", "madql": "MADQL", "mappo": "MAPPO",
        "ippo": "IPPO"}  # fmt: skip
COLOUR = {"baseline": NEUTRAL[0], "reference": NEUTRAL[1], "madql": SERIES[0],
          "mappo": SERIES[1], "ippo": SERIES[2]}  # fmt: skip
# condition -> (arm, planner, marker shape, hollow, label, row offset)
CONDS = {
    "off-astar": ("off", "astar", "circle", False, "OFF, A*", -0.25),
    "off-rrtstar": ("off", "rrtstar", "circle", True, "OFF, RRT*", 0.0),
    "rsd-astar": ("rsd", "astar", "square", False, "R+S+D, A*", 0.25),
}
POLICIES = [f"{f}-{v}-s{s}" for f, v in (("madql", "hist"), ("mappo", "v5"), ("ippo", "v5"))
            for s in (1, 2, 3)]  # fmt: skip


def family(label: str) -> str:
    return label.split("-")[0]


def arm(r: dict[str, Any]) -> str:
    if r.get("shield") == "predictive":
        return "shield"
    return "rsd" if r.get("supervisor_mode") not in (None, "off", "OFF") else "off"


def boot_ratio(num: np.ndarray, den: np.ndarray, seeds: Sequence[int],
               rng: np.random.Generator) -> tuple[float, float]:  # fmt: skip
    """Percentile CI of Σ num / Σ den, resampling test seeds (clusters)."""
    ids = sorted(set(seeds))
    pos = np.array([ids.index(s) for s in seeds])
    sn = np.bincount(pos, weights=num, minlength=len(ids))
    sd = np.bincount(pos, weights=den, minlength=len(ids))
    idx = rng.integers(0, len(ids), size=(N_BOOT, len(ids)))
    ratios = sn[idx].sum(axis=1) / sd[idx].sum(axis=1)
    return float(np.percentile(ratios, 2.5)), float(np.percentile(ratios, 97.5))


def boot_mean(x: np.ndarray, seeds: Sequence[int], rng: np.random.Generator) -> tuple[float, float]:
    """Percentile CI of the mean of ``x``, resampling test seeds (clusters)."""
    return boot_ratio(x, np.ones_like(x), seeds, rng)


def summary(recs: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pooled completion, mean flow time and conflicts per episode per family × condition."""
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in recs:
        for cond, (a, planner, *_rest) in CONDS.items():
            if arm(r) == a and r["planner"] == planner:
                groups[(family(r["label"]), cond)].append(r)
    rng = np.random.default_rng(0)
    rows = []
    for fam in FAMILIES:
        for cond in CONDS:
            rs = groups.get((fam, cond), [])
            if not rs:
                continue
            seeds = [int(r["seed"]) for r in rs]
            dl = np.array([r["delivered"] for r in rs], float)
            rl = np.array([r["released"] for r in rs], float)
            fr = [r for r in rs if r["mean_flow_time"] is not None
                  and not math.isnan(r["mean_flow_time"])]  # fmt: skip
            ft = np.array([r["mean_flow_time"] for r in fr], float)
            lb = np.array([r[FLOW_LB] for r in rs], float)
            cf = np.array([r["conflicts_total"] for r in rs], float)
            c_lo, c_hi = boot_ratio(dl, rl, seeds, rng)
            f_lo, f_hi = boot_mean(ft, [int(r["seed"]) for r in fr], rng)
            b_lo, b_hi = boot_mean(lb, seeds, rng)
            k_lo, k_hi = boot_mean(cf, seeds, rng)
            rows.append({
                "family": fam, "condition": cond, "episodes": len(rs), "seeds": len(set(seeds)),
                "completion": dl.sum() / rl.sum(), "completion_low": c_lo, "completion_high": c_hi,
                "flow_episodes": len(ft), "flow_delivered_only": float(ft.mean()),
                "flow_low": f_lo, "flow_high": f_hi,
                "flow_lb_all_released": float(lb.mean()), "flow_lb_low": b_lo,
                "flow_lb_high": b_hi,
                "conflicts_per_episode": float(cf.mean()), "conflicts_low": k_lo,
                "conflicts_high": k_hi,
            })  # fmt: skip
    return rows


def write_csv(path: Path, rows: Sequence[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def _cond_legend() -> list[tuple[str, str, str]]:
    return [(c[4], NEUTRAL[0], c[2] + ("-hollow" if c[3] else "")) for c in CONDS.values()]


def fig_outcomes(rows: Sequence[dict[str, Any]]) -> str:
    fig = Figure(900, 420, "E5: completion and flow time by controller",
                 "Pooled over the three dynamics levels, both allocators and (learned) the three "
                 "training seeds; 50 test seeds. Lines are 95 % cluster-bootstrap intervals "
                 "over test seeds.")  # fmt: skip
    fig.legend = [*_cond_legend(), ("lower bound, all released tasks", NEUTRAL[1],
                                    "diamond-hollow")]  # fmt: skip
    cats = [NAME[f] for f in FAMILIES]
    flows = [r["flow_lb_high"] for r in rows]
    ax1 = fig.add(Axes(120, 132, 320, 250, xlim=(0.5, 1.0), ycats=cats,
                       title="Completion (delivered / released)"))  # fmt: skip
    ax2 = fig.add(Axes(560, 132, 310, 250, xlim=(40, max(flows) * 1.05), ycats=cats,
                       title="Flow time, delivered tasks only (steps)"))  # fmt: skip
    for r in rows:
        i = FAMILIES.index(r["family"])
        _a, _p, shape, hollow, lab, off = CONDS[r["condition"]]
        col = COLOUR[r["family"]]
        tip = f"{NAME[r['family']]}, {lab}: "
        ax1.hrange(i + off, r["completion_low"], r["completion_high"], col)
        ax1.point(r["completion"], i + off, col, shape=shape, hollow=hollow,
                  title=tip + f"{r['completion']:.3f} [{r['completion_low']:.3f}, "
                  f"{r['completion_high']:.3f}], n = {r['episodes']}")  # fmt: skip
        ax2.hrange(i + off, r["flow_low"], r["flow_high"], col)
        ax2.point(r["flow_delivered_only"], i + off, col, shape=shape, hollow=hollow,
                  title=tip + f"delivered only {r['flow_delivered_only']:.1f} "
                  f"[{r['flow_low']:.1f}, {r['flow_high']:.1f}], n = {r['flow_episodes']}")  # fmt: skip
        ax2.point(r["flow_lb_all_released"], i + off, NEUTRAL[1], shape="diamond", hollow=True,
                  r=3.5, title=tip + f"lower bound, all released tasks "
                  f"{r['flow_lb_all_released']:.1f} [{r['flow_lb_low']:.1f}, "
                  f"{r['flow_lb_high']:.1f}]")  # fmt: skip
    fig.notes = ["Flow time, delivered tasks only, is conditional on delivery: it leaves out "
                 "undelivered tasks and so flatters controllers that deliver less (MADQL under "
                 "OFF delivers 38–80 % of tasks). The hollow diamond is a lower bound over all "
                 "released tasks (each undelivered task counted at t_end − release); for MADQL "
                 "OFF and the reference follower the two differ widely, so their delivered-only "
                 "values are not comparable with the other controllers. Shield arm not shown."]  # fmt: skip
    return fig.svg()


def fig_conflicts(rows: Sequence[dict[str, Any]]) -> str:
    fig = Figure(640, 400, "E5: conflicts per episode by controller (log scale)",
                 "Proposed conflicts (robot–robot + robot–obstacle) per episode, each resolved by "
                 "the arbiter before motion; same pooling "
                 "as the completion figure.")  # fmt: skip
    fig.legend = _cond_legend()
    cats = [NAME[f] for f in FAMILIES]
    lo = min(r["conflicts_low"] for r in rows if r["conflicts_low"] > 0)
    hi = max(r["conflicts_high"] for r in rows)
    ax = fig.add(Axes(120, 120, 480, 240, xlim=(10 ** math.floor(math.log10(lo)),
                                                10 ** math.ceil(math.log10(hi))),
                      xlog=True, ycats=cats, xlabel="conflicts per episode"))  # fmt: skip
    for r in rows:
        i = FAMILIES.index(r["family"])
        _a, _p, shape, hollow, lab, off = CONDS[r["condition"]]
        col = COLOUR[r["family"]]
        ax.hrange(i + off, max(r["conflicts_low"], lo), r["conflicts_high"], col)
        ax.point(r["conflicts_per_episode"], i + off, col, shape=shape, hollow=hollow,
                 title=f"{NAME[r['family']]}, {lab}: {r['conflicts_per_episode']:.2f} "
                 f"[{r['conflicts_low']:.2f}, {r['conflicts_high']:.2f}]")  # fmt: skip
    fig.notes = ["Counts are proposed conflicts. The engine's arbiter runs for every "
                 "controller and resolves each proposed conflict before motion (physical "
                 "collisions: 0 in all 9 750 episodes). Under OFF the deadlock resolver is off "
                 "for both the reference follower and the learned controllers (on for the "
                 "baseline), so reference vs learned (H4) is resolver-matched: the difference "
                 "is the controller, not the resolver."]  # fmt: skip
    return fig.svg()


def fig_contrast(rows: Sequence[dict[str, Any]], metric: str, title: str, sub: str,
                 xlabel: str, note: str) -> str:  # fmt: skip
    sel = {r["policy"]: r for r in rows if r["metric"] == metric}
    pols = [p for p in POLICIES if p in sel]
    lo = min(sel[p]["low"] for p in pols)
    hi = max(sel[p]["high"] for p in pols)
    pad = 0.08 * (hi - min(lo, 0.0))
    fig = Figure(640, 420, title, sub)
    ax = fig.add(Axes(140, 90, 460, 270, xlim=(min(lo, 0.0) - pad, max(hi, 0.0) + pad),
                      ycats=pols, xlabel=xlabel))  # fmt: skip
    ax.vline(0.0, AXIS, dash="4 3")
    for i, p in enumerate(pols):
        r = sel[p]
        col = COLOUR[family(p)]
        ax.hrange(i, r["low"], r["high"], col)
        ax.point(r["mean_diff"], i, col,
                 title=f"{p}: {r['mean_diff']:.3g} [{r['low']:.3g}, {r['high']:.3g}], "
                 f"{r['n_seeds']} seeds / {r['n_pairs']} pairs, Holm p = {r['holm_p']:.2g}")  # fmt: skip
    fig.notes = [note]
    return fig.svg()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--records", type=Path, default=Path("results/final/e5/records.jsonl"))
    ap.add_argument("--analysis", type=Path,
                    default=Path("results/final/e5/analysis/analysis.json"))  # fmt: skip
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    recs = [json.loads(ln) for ln in a.records.read_text("utf-8").splitlines() if ln.strip()]
    if any(r["status"] != "ok" for r in recs):
        raise SystemExit("records contain non-ok episodes: report them before plotting")
    res = json.loads(a.analysis.read_text("utf-8"))
    a.out.mkdir(parents=True, exist_ok=True)
    rows = summary(with_flow_bound(recs))
    write_csv(a.out / "e5_outcomes.csv", rows)
    (a.out / "e5_outcomes.svg").write_text(fig_outcomes(rows), "utf-8")
    (a.out / "e5_conflicts.svg").write_text(fig_conflicts(rows), "utf-8")
    f1 = [r for r in res["f1"] if r["metric"] == "completion"]
    write_csv(a.out / "e5_f1_completion.csv", f1)
    worst = max(r["holm_p"] for r in f1)
    (a.out / "e5_f1_completion.svg").write_text(fig_contrast(
        res["f1"], "completion", "E5 F1: completion gain from R+S+D (R+S+D − OFF, A*)",
        "Per policy, 300 pairs (50 test seeds × 3 levels × 2 allocators); 95 % cluster-"
        "bootstrap interval over the 50 seeds.", "completion difference (R+S+D − OFF)",
        f"Seed-level Wilcoxon; largest Holm-adjusted p over the nine policies: {worst:.1e} "
        "(tables.md §7). PPO "
        "gains are small because OFF completion is already ≥ 0.97."), "utf-8")  # fmt: skip
    write_csv(a.out / "e5_h6_ro.csv", [r for r in res["h6"] if r["metric"] == "ro_conflicts"])
    (a.out / "e5_h6_ro.svg").write_text(fig_contrast(
        res["h6"], "ro_conflicts", "E5 H6: robot–obstacle conflicts, predictive shield − off",
        "Full dynamics, A*, auction; one pair per test seed (50 per policy); 95 % bootstrap "
        "interval over seeds.", "robot–obstacle conflicts per episode (shield − off)",
        "Negative = fewer robot–obstacle conflicts with the shield. Completion and wait ratio "
        "show no Holm-significant change (tables.md §6)."), "utf-8")  # fmt: skip
    src = [f"- `{p.as_posix()}` sha256 `{sha256(p)}`" for p in (a.records, a.analysis)]
    (a.out / "SOURCES.md").write_text(
        "# E5 figure sources\n\nGenerated by `tools/figures/final_e5.py` (reads only).\n\n"
        + "\n".join(src) + "\n", "utf-8")  # fmt: skip
    print("wrote", sorted(p.name for p in a.out.iterdir()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
