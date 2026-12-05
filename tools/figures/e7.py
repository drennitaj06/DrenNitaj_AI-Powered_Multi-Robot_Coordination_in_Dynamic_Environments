"""E7 figures (Issue #7), drawn from the E7 analysis output only.

Input (read only): ``results/final/e7/analysis/analysis.json`` (from
``python -m robocoord.experiments.e7_analysis``). Output: SVG + CSV per figure and ``SOURCES.md``
(SHA-256 of the records and the analysis file).

Usage (from the repository root)::

    python -m robocoord.experiments.e7_analysis
    python tools/figures/e7.py --out results/final/e7/figures

Unit = test seed (50 per family × arm). Intervals: 95 % bootstrap over seeds (levels) and 95 %
paired bootstrap over seeds (differences). Families are drawn side by side, never pooled.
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

FAMILIES = ("e7-synthetic", "e7-nyc", "e7-maze")
FNAME = {"e7-synthetic": "Synthetic", "e7-nyc": "NYC taxi", "e7-maze": "Maze"}
ARMS = ("reference", "baseline", "madql-s2-off", "madql-s2-rsd", "mappo-s3-off", "mappo-s3-rsd")
ANAME = {"reference": "Reference follower", "baseline": "Baseline",
         "madql-s2-off": "MADQL, OFF", "madql-s2-rsd": "MADQL, R+S+D",
         "mappo-s3-off": "MAPPO, OFF", "mappo-s3-rsd": "MAPPO, R+S+D"}  # fmt: skip
ACOL = {"reference": NEUTRAL[1], "baseline": NEUTRAL[0], "madql-s2-off": SERIES[1],
        "madql-s2-rsd": SERIES[1], "mappo-s3-off": SERIES[0], "mappo-s3-rsd": SERIES[0]}  # fmt: skip
HOLLOW = {"madql-s2-off": True, "mappo-s3-off": True}
CMP = {"off": "OFF", "f1": "F1", "f2": "F2"}


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write_csv(path: Path, rows: Sequence[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        fields = list(dict.fromkeys(k for r in rows for k in r))
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def _desc(a: dict[str, Any], fam: str, arm: str) -> dict[str, Any]:
    return next(r for r in a["descriptive"] if r["family"] == fam and r["arm"] == arm)


def _legend() -> list[tuple[str, str, str]]:
    return [("rule-based", NEUTRAL[0], "square"), ("MADQL", SERIES[1], "circle"),
            ("MAPPO", SERIES[0], "circle"), ("hollow = OFF, filled = R+S+D", NEUTRAL[1],
                                             "circle-hollow")]  # fmt: skip


def _arm_point(ax: Axes, x: float, i: int, arm: str, tip: str) -> None:
    shape = "square" if arm in ("reference", "baseline") else "circle"
    ax.point(x, i, ACOL[arm], shape=shape, hollow=HOLLOW.get(arm, False), title=tip)


def fig_levels(a: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    fig = Figure(1000, 470, "E7: completion and flow time by family and arm",
                 "Mean over the 50 test seeds with 95 % bootstrap intervals over seeds. Families "
                 "are analysed separately; no pooled estimate.")  # fmt: skip
    fig.legend = [*_legend(), ("flow lower bound, all released tasks", NEUTRAL[2],
                               "diamond-hollow")]  # fmt: skip
    cats = [ANAME[x] for x in ARMS]
    rows = []
    for j, fam in enumerate(FAMILIES):
        x0 = 170 + j * 280
        yc = cats if j == 0 else [""] * len(cats)
        ax = fig.add(Axes(x0, 130, 220, 120, xlim=(0.0, 1.0), ycats=yc,
                          title=f"{FNAME[fam]}: completion"))  # fmt: skip
        hi = max(_desc(a, fam, x)["flow_lb_all_released_mean"] or 0 for x in ARMS)
        ax2 = fig.add(Axes(x0, 300, 220, 120, xlim=(0.0, 1.08 * hi), ycats=yc,
                           title=f"{FNAME[fam]}: flow time (steps)"))  # fmt: skip
        for i, arm in enumerate(ARMS):
            d = _desc(a, fam, arm)
            ax.hrange(i, d["completion_low"], d["completion_high"], ACOL[arm])
            _arm_point(ax, d["completion_mean"], i, arm,
                       f"{FNAME[fam]}, {ANAME[arm]}: {d['completion_mean']:.3f} "
                       f"[{d['completion_low']:.3f}, {d['completion_high']:.3f}]; all tasks "
                       f"delivered in {d['episodes_all_tasks_delivered']}/50 episodes")  # fmt: skip
            if d["flow_delivered_only_mean"] is not None:
                ax2.hrange(i, d["flow_low"], d["flow_high"], ACOL[arm])
                _arm_point(ax2, d["flow_delivered_only_mean"], i, arm,
                           f"{FNAME[fam]}, {ANAME[arm]}: delivered only "
                           f"{d['flow_delivered_only_mean']:.1f} [{d['flow_low']:.1f}, "
                           f"{d['flow_high']:.1f}], {d['flow_episodes']} episodes")  # fmt: skip
            lb = d["flow_lb_all_released_mean"]
            ax2.point(lb, i, NEUTRAL[2], shape="diamond", hollow=True, r=3.5,
                      title=f"{FNAME[fam]}, {ANAME[arm]}: lower bound {lb:.1f}")  # fmt: skip
            rows.append({k: d[k] for k in ("family", "arm", "completion_mean", "completion_low",
                                           "completion_high", "episodes_all_tasks_delivered",
                                           "episodes_at_step_limit", "flow_delivered_only_mean",
                                           "flow_low", "flow_high", "flow_episodes",
                                           "flow_lb_all_released_mean")})  # fmt: skip
    fig.notes = ["Flow time is over delivered tasks only and conditional on delivery; where an "
                 "arm delivers far fewer tasks (MADQL OFF; most arms in the maze family) it is "
                 "not comparable across arms. The hollow grey diamond is a lower bound over all "
                 "released tasks (undelivered tasks counted at t_end − release). Twelve MADQL "
                 "OFF maze episodes delivered no task and have no flow value."]  # fmt: skip
    return fig.svg(), rows


def fig_conflicts(a: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    fig = Figure(1000, 330, "E7: proposed conflicts per episode (log scale)",
                 "Mean over 50 test seeds, 95 % bootstrap intervals over seeds. Proposed "
                 "conflicts are cancelled by the arbiter before motion; physical collisions were "
                 "0 in all 900 episodes.")  # fmt: skip
    fig.legend = _legend()
    cats = [ANAME[x] for x in ARMS]
    rows = [{k: r[k] for k in ("family", "arm", "conflicts_mean", "conflicts_low",
                               "conflicts_high", "conf_RRv_mean", "conf_RRs_mean",
                               "conf_ROv_mean", "conf_ROs_mean")}
            for r in a["descriptive"]]  # fmt: skip
    lo = min(r["conflicts_low"] for r in rows if r["conflicts_low"] > 0)
    hi = max(r["conflicts_high"] for r in rows)
    xlim = (10 ** math.floor(math.log10(lo)), 10 ** math.ceil(math.log10(hi)))
    for j, fam in enumerate(FAMILIES):
        ax = fig.add(Axes(170 + j * 280, 120, 220, 140, xlim=xlim, xlog=True,
                          ycats=cats if j == 0 else [""] * len(cats), title=FNAME[fam],
                          xlabel="conflicts per episode"))  # fmt: skip
        for i, arm in enumerate(ARMS):
            d = _desc(a, fam, arm)
            ax.hrange(i, max(d["conflicts_low"], xlim[0]), d["conflicts_high"], ACOL[arm])
            _arm_point(ax, max(d["conflicts_mean"], xlim[0]), i, arm,
                       f"{FNAME[fam]}, {ANAME[arm]}: {d['conflicts_mean']:.2f} "
                       f"[{d['conflicts_low']:.2f}, {d['conflicts_high']:.2f}]; RRv "
                       f"{d['conf_RRv_mean']:.1f}, ROv {d['conf_ROv_mean']:.1f}")  # fmt: skip
    fig.notes = ["The reference follower proposes the coordinator's suggested move without "
                 "conflict resolution (diagnostic controller); its counts are mostly robot–robot "
                 "vertex conflicts. MAPPO's maze counts are concentrated in a few seeds (median "
                 "9.5 vs mean 60.1 under OFF)."]  # fmt: skip
    return fig.svg(), rows


def fig_contrasts(a: dict[str, Any], metric: str, title: str, unit: str,
                  note: str) -> tuple[str, list[dict[str, Any]]]:  # fmt: skip
    sel = [r for r in a["comparisons"] if r["metric"] == metric
           and r["comparison_family"] in CMP]  # fmt: skip
    labels = list(dict.fromkeys(f"{CMP[r['comparison_family']]}: {ANAME[r['x']]} − "
                                f"{ANAME[r['y']]}" for r in sel))  # fmt: skip
    fig = Figure(1060, 140 + 22 * len(labels) + 90, title,
                 "Mean paired difference (x − y) over test seeds with 95 % paired-bootstrap "
                 "interval. Filled = Holm-adjusted Wilcoxon p < 0.05; hollow = not significant; "
                 "grey = descriptive family F2 (no test).")  # fmt: skip
    fig.legend = [("MADQL", SERIES[1], "circle"), ("MAPPO", SERIES[0], "circle"),
                  ("not significant", NEUTRAL[1], "circle-hollow"),
                  ("descriptive (F2)", NEUTRAL[2], "circle")]  # fmt: skip
    rows = []
    for j, fam in enumerate(FAMILIES):
        fr = [r for r in sel if r["family"] == fam]
        lo = min(min(r["low"] for r in fr), 0.0)
        hi = max(max(r["high"] for r in fr), 0.0)
        pad = 0.08 * (hi - lo or 1.0)
        ax = fig.add(Axes(330 + j * 245, 120, 190, 22 * len(labels), xlim=(lo - pad, hi + pad),
                          ycats=labels if j == 0 else [""] * len(labels), title=FNAME[fam],
                          xlabel=unit))  # fmt: skip
        ax.vline(0.0, AXIS, dash="4 3")
        for r in fr:
            i = labels.index(f"{CMP[r['comparison_family']]}: {ANAME[r['x']]} − {ANAME[r['y']]}")
            col = NEUTRAL[2] if not r["tested"] else ACOL[r["x"]]
            ax.hrange(i, r["low"], r["high"], col, width=1.5)
            sig = "" if not r["tested"] else (f", Holm p = {r['holm_p']:.2g} (m = "
                                              f"{r['holm_m']})")  # fmt: skip
            ax.point(r["mean_diff"], i, col, hollow=bool(r["tested"] and not r["significant"]),
                     r=4, title=f"{FNAME[fam]}, {labels[i]}: {r['mean_diff']:.3g} "
                     f"[{r['low']:.3g}, {r['high']:.3g}], n = {r['n_pairs']}{sig}")  # fmt: skip
            rows.append({k: r.get(k) for k in ("family", "comparison_family", "x", "y", "metric",
                                               "n_pairs", "excluded", "mean_diff", "low", "high",
                                               "p", "holm_p", "holm_m", "significant", "p_exact",
                                               "holm_p_exact", "r", "flow_caveat")})  # fmt: skip
    fig.notes = [note]
    return fig.svg(), rows


def fig_workload(a: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    rows = a["investigations"]["workload_seeds"]
    fig = Figure(1000, 420, "E7: completion versus workload per seed",
                 "Workload = sum over the scheduled tasks of the shortest pickup → drop-off path, "
                 "divided by the 8 robots (online arrivals and approach legs excluded; NYC "
                 "schedules every task). One point per test seed. Descriptive association only.")  # fmt: skip
    fig.legend = [(ANAME[x], ACOL[x], "square" if x == "baseline" else "circle")
                  for x in ("baseline", "mappo-s3-rsd", "madql-s2-rsd")]  # fmt: skip
    xmax = max(r["work_per_robot"] for r in rows) * 1.05
    rho = {r["family"]: r for r in a["investigations"]["workload"]}
    for j, fam in enumerate(FAMILIES):
        ax = fig.add(Axes(90 + j * 300, 130, 250, 210, xlim=(0, xmax), ylim=(0, 1.02),
                          xlabel="workload per robot (steps)",
                          ylabel="completion" if j == 0 else "",
                          title=f"{FNAME[fam]}  (ρ baseline {rho[fam]['rho_baseline']:.2f})"))  # fmt: skip
        for r in rows:
            if r["family"] != fam:
                continue
            for arm in ("madql-s2-rsd", "mappo-s3-rsd", "baseline"):
                ax.point(r["work_per_robot"], r[f"completion_{arm}"], ACOL[arm], r=2.8,
                         shape="square" if arm == "baseline" else "circle",
                         title=f"{FNAME[fam]}, seed {r['seed']}, {ANAME[arm]}: work "
                         f"{r['work_per_robot']:.1f}, completion "
                         f"{r[f'completion_{arm}']:.3f}")  # fmt: skip
    fig.notes = ["Spearman ρ between workload and baseline completion: synthetic "
                 f"{rho['e7-synthetic']['rho_baseline']:.2f}, NYC "
                 f"{rho['e7-nyc']['rho_baseline']:.2f}, maze {rho['e7-maze']['rho_baseline']:.2f}"
                 ". Workload varies with the scenario, so this is an association across "
                 "instances, not an experimental effect; synthetic and NYC workloads are not on "
                 "the same footing (online arrivals)."]  # fmt: skip
    return fig.svg(), rows


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="E7 figures (read only)")
    ap.add_argument("--analysis", type=Path,
                    default=Path("results/final/e7/analysis/analysis.json"))  # fmt: skip
    ap.add_argument("--records", type=Path, default=Path("results/final/e7/records.jsonl"))
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    res = json.loads(a.analysis.read_text("utf-8"))
    if res["integrity"]["not_ok"] or res["integrity"]["missing"]:
        raise SystemExit("analysis reports missing or non-ok episodes: report them first")
    a.out.mkdir(parents=True, exist_ok=True)
    figs = {
        "e7_levels": fig_levels(res),
        "e7_conflicts": fig_conflicts(res),
        "e7_contrasts_completion": fig_contrasts(
            res, "completion", "E7: paired differences in completion", "Δ completion",
            "OFF and F2 compare with the rule-based controllers; F1 is R+S+D − OFF for the same "
            "policy. NYC F1 MAPPO is significant only with SciPy's normal approximation (5 "
            "non-zero seeds; exact p = 0.062)."),
        "e7_contrasts_flow": fig_contrasts(
            res, "flow_time_delivered_only", "E7: paired differences in flow time (delivered "
            "tasks only)", "Δ flow time (steps)",
            "Rows where either arm's mean completion is below 0.95 carry the flow caveat (see "
            "tables.md): the delivered-only flow then compares different task subsets. MADQL "
            "OFF in the maze family: 12 seeds excluded (no delivery)."),
        "e7_workload": fig_workload(res),
    }  # fmt: skip
    for name, (svg, rows) in figs.items():
        (a.out / f"{name}.svg").write_text(svg, "utf-8")
        write_csv(a.out / f"{name}.csv", rows)
    src = [f"- `{p.as_posix()}` sha256 `{_sha(p)}`" for p in (a.records, a.analysis)]
    (a.out / "SOURCES.md").write_text(
        "# E7 figure sources\n\nGenerated by `tools/figures/e7.py` (reads only) after "
        "`python -m robocoord.experiments.e7_analysis`. Each SVG has a CSV with the plotted "
        "values.\n\n" + "\n".join(src) + "\n", "utf-8")  # fmt: skip
    print("wrote", sorted(p.name for p in a.out.iterdir()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
