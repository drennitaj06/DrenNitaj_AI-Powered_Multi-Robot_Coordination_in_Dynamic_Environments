"""Tables, figures and the screenshot manifest of the browser-dashboard campaign (read only).

Reads ``<campaign>/plan.json`` and every ``<campaign>/runs/<id>/{run.json,trace.jsonl}`` written by
``campaign.py``; never runs a simulation. Every number keeps its source in its column name:

* ``engine_*``: the engine's own episode summary, as the dashboard reported it at the end;
* ``records_*``: counters the dashboard derived from the engine's step records (``Timeline``);
* ``trace_*``: recomputed here from the copied trace file (an independent cross-check);
* ``dashboard_*``: measured by the dashboard session (wall-clock time; not NFR-PERF evidence).

Usage (from the repository root)::

    python tools/dashboard_campaign/analyse.py --campaign results/evidence/dashboard_campaign \
        --out results/evidence/dashboard_campaign/analysis [--curate-to docs/screenshots/experiments]

Single seed (10 020) per configuration: the results are demonstrations, not statistical evidence;
cells and pooled rows are descriptive only.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import statistics
import sys
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "figures"))

from svgplot import NEUTRAL, SERIES, SURFACE, TEXT, Axes, Figure

KINDS = ("RRv", "RRs", "ROv", "ROs", "INV")
SETTINGS = [  # (label, controller, rsd, shield)
    ("Baseline", "baseline", False, False),
    ("Baseline + shield", "baseline", False, True),
    ("Reference", "reference", False, False),
    ("Reference + shield", "reference", False, True),
    *[
        (f"{n}{' R+S+D' if rsd else ''}{' + shield' if sh else ''}", c, rsd, sh)
        for c, n in (("madql", "MADQL"), ("mappo", "MAPPO"), ("ippo", "IPPO"))
        for rsd in (False, True)
        for sh in (False, True)
    ],
]
COMBOS = [("astar", "auction"), ("astar", "sequential"), ("rrtstar", "auction"),
          ("rrtstar", "sequential")]  # fmt: skip
PNAME = {"astar": "A*", "rrtstar": "RRT*"}
FAMILY_COLOUR = {"baseline": NEUTRAL[0], "reference": NEUTRAL[1], "madql": SERIES[1],
                 "mappo": SERIES[0], "ippo": SERIES[2]}  # fmt: skip
FAMILY_SHAPE = {"baseline": "square", "reference": "diamond", "madql": "circle",
                "mappo": "circle", "ippo": "triangle"}  # fmt: skip
FAMILY_NAME = {"baseline": "Right-of-way baseline", "reference": "Reference follower",
               "madql": "MADQL (seed 2)", "mappo": "MAPPO (seed 3)", "ippo": "IPPO (seed 3)"}  # fmt: skip
BLUE = ("#cce3fd", "#b6d5f8", "#9dc8f7", "#84b9f3", "#6aabf1", "#519ced", "#338ced", "#257de0",
        "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e")  # fmt: skip


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def setting_label(c: dict[str, Any]) -> str:
    for lab, ctrl, rsd, sh in SETTINGS:
        if (ctrl, rsd, sh) == (c["controller"], c["supervisor"], c["shield"]):
            return lab
    raise KeyError(c)


def scen_name(value: str) -> str:
    return value.replace("level:", "level: ") if value.startswith("level:") else Path(value).stem


# ====================================================================== rows
def trace_counts(path: Path) -> dict[str, Any]:
    """Recomputed from the trace file itself (independent of the dashboard's Timeline)."""
    steps = delivered = calls = shield = sup = 0
    kinds: Counter[str] = Counter()
    summary = None
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("type") == "step":
                steps += 1
                delivered += len(r.get("delivered") or [])
                calls += len(r.get("plans") or [])
                shield += len(r.get("shield") or [])
                sup += len(r.get("supervisor") or [])
                kinds.update(e[0] for e in r.get("events") or [] if e[0] in KINDS)
            elif r.get("type") == "summary":
                summary = r.get("metrics")
    return {"steps": steps, "delivered": delivered, "planner_calls": calls, "shield": shield,
            "supervisor": sup, "conflicts": sum(kinds.values()), "kinds": dict(kinds),
            "summary": summary}  # fmt: skip


def build_rows(camp: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    plan = json.loads((camp / "plan.json").read_text("utf-8"))
    rows = []
    for r in plan["runs"]:
        d = camp / "runs" / r["id"]
        if not (d / "run.json").is_file():
            continue
        rec = json.loads((d / "run.json").read_text("utf-8"))
        p = rec["page"]
        e, m, run = p["metrics"]["engine"], p["metrics"]["records"], p["run_entry"]
        c, info = r["config"], p["config"]["scenario_info"]
        tc = trace_counts(d / "trace.jsonl")
        row: dict[str, Any] = {
            "run_id": r["id"],
            "kind": r["kind"],
            "compare_with": r["compare_with"] or "",
            "scenario": c["scenario"],
            "planner": c["planner"],
            "allocator": c["allocator"],
            "controller": c["controller"],
            "policy_seed": c["policy_seed"] or "",
            "rsd": c["supervisor"],
            "shield": c["shield"],
            "setting": setting_label(c),
            "seed": c["seed"],
            "map": f"{info['width']}x{info['height']}",
            "robots": info["robots"],
            "horizon": p["max_steps"],
            "end": p["status"],
            "engine_steps": e["steps"],
            "engine_tasks_released": e["tasks_released"],
            "engine_tasks_delivered": e["tasks_delivered"],
            "engine_completion_rate": e["completion_rate"],
            "engine_makespan": e["makespan"],
            "engine_mean_flow_time": e["mean_flow_time"],
            "engine_utilisation": e["utilisation"],
            "engine_wait_ratio": e["wait_ratio"],
            "engine_path_efficiency": e["path_efficiency"],
            "engine_conflicts_total": e["conflicts_total"],
            **{f"engine_conflicts_{k}": e["conflicts"].get(k, 0) for k in KINDS},
            "engine_conflicts_per_100_robot_steps": e["conflicts_per_100_robot_steps"],
            "engine_physical_collisions": e["physical_collisions"],
            "engine_planner_calls": e["planner_calls"],
            "engine_throughput_per_100_steps": e["throughput_per_100_steps"],
            "engine_shield_interventions": (e.get("shield") or {}).get("interventions", ""),
            "engine_supervisor_modified_robot_steps": (e.get("supervisor") or {}).get(
                "modified_robot_steps", ""
            ),
            "records_replans": m["replans_cum"],
            "records_map_events": m["map_events_cum"],
            "records_deadlock_events": m["deadlock_cum"],
            "records_endpoint_events": m["endpoint_cum"],
            "records_supervisor_changes": m["supervisor_cum"],
            "records_shield_interventions": m["shield_cum"],
            "trace_steps": tc["steps"],
            "trace_delivered": tc["delivered"],
            "trace_conflicts": tc["conflicts"],
            "trace_planner_calls": tc["planner_calls"],
            "trace_shield_interventions": tc["shield"],
            "trace_supervisor_changes": tc["supervisor"],
            "dashboard_mean_step_ms": run["mean_step_ms"],
            "dashboard_episode_wall_s": rec["episode_wall_s"],
            "session": rec["session"],
            "screenshot": f"runs/{r['id']}/screenshot.png",
            "screenshot_sha256": rec["screenshot_sha256"],
            "trace": f"runs/{r['id']}/trace.jsonl",
            "trace_sha256": rec["trace_sha256"],
        }
        cross = [
            tc["steps"] == e["steps"],
            tc["delivered"] == e["tasks_delivered"],
            tc["conflicts"] == e["conflicts_total"],
            tc["planner_calls"] == e["planner_calls"],
            tc["shield"] == m["shield_cum"],
            tc["supervisor"] == m["supervisor_cum"],
            tc["summary"] is not None and tc["summary"]["tasks_delivered"] == e["tasks_delivered"],
            sha256(d / "trace.jsonl") == rec["trace_sha256"],
            sha256(d / "screenshot.png") == rec["screenshot_sha256"],
        ]
        row["trace_crosscheck_ok"] = all(cross)
        row["run_checks_ok"] = rec["ok"]
        rows.append(row)
    return plan, rows


def write_csv(path: Path, rows: Sequence[dict[str, Any]]) -> None:
    with open(path, "x", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


# ====================================================================== tables
def f2(v: float | None) -> str:
    return "n/a" if v is None else f"{v:.2f}"


def tables(plan: dict[str, Any], rows: list[dict[str, Any]], verify: dict[str, Any]) -> str:
    main = [r for r in rows if r["kind"] == "main"]
    out = ["# Browser-dashboard campaign: tables", "",
           f"Seed {plan['seed']} for every run (a single-seed demonstration; no statistics). "
           "Columns name their source: *engine* = the engine's episode summary as the dashboard "
           "reported it; *records* = counted from the engine's step records; *trace* = recomputed "
           "from the copied trace file.", ""]  # fmt: skip
    # coverage
    out += ["## T1. Coverage", "",
            "| Scenario | Map, robots, horizon | Executed | Main | Sample checks | Repeats | Not run (redundant) | Checks passed |",
            "|---|---|---:|---:|---:|---:|---:|---:|"]  # fmt: skip
    nr = Counter(x["id"].split("__")[0] for x in plan["not_run"])
    for sc in plan["scenarios"]:
        rs = [r for r in rows if r["scenario"] == sc]
        k = Counter(r["kind"] for r in rs)
        slug = sc.replace("level:", "level-") if sc.startswith("level:") else Path(sc).stem
        ok = sum(1 for r in rs if r["run_checks_ok"] and r["trace_crosscheck_ok"])
        out.append(f"| {scen_name(sc)} | {rs[0]['map']}, {rs[0]['robots']}, {rs[0]['horizon']} | "
                   f"{len(rs)} | {k['main']} | {k['check-obstacle-free-shield'] + k['check-baseline-shield']} | "
                   f"{k['repeat']} | {nr[slug]} | {ok}/{len(rs)} |" if rs else f"| {scen_name(sc)} | not run | | | | | | |")  # fmt: skip
    out += ["", f"Total executed: {len(rows)} of {plan['counts']['total']} planned; "
            f"{plan['valid_combinations']} valid combinations, of which {len(plan['not_run'])} redundant "
            "ones are represented by sample checks (listed by id in `plan.json`).", ""]  # fmt: skip
    # per setting
    out += ["## T2. By controller and execution layers (main runs, all scenarios, planners and allocators)", "",
            "Pooled over heterogeneous scenarios: a descriptive overview, not a comparison of algorithms.", "",
            "| Setting | Runs | All delivered | Horizon reached | Completion (engine): median [min] | Proposed conflicts per 100 robot-steps (engine): median | Physical collisions (engine) | Shield interventions (engine), total | Supervisor changes (engine), total |",
            "|---|---:|---:|---:|---|---:|---:|---:|---:|"]  # fmt: skip
    for lab, *_ in SETTINGS:
        rs = [r for r in main if r["setting"] == lab]
        if not rs:
            continue
        comp = [r["engine_completion_rate"] for r in rs]
        cp = [r["engine_conflicts_per_100_robot_steps"] for r in rs]
        sh = sum(int(r["engine_shield_interventions"] or 0) for r in rs)
        sup = sum(int(r["engine_supervisor_modified_robot_steps"] or 0) for r in rs)
        out.append(f"| {lab} | {len(rs)} | {sum(r['end'] == 'completed' for r in rs)} | "
                   f"{sum(r['end'] == 'horizon' for r in rs)} | {f2(statistics.median(comp))} [{f2(min(comp))}] | "
                   f"{f2(statistics.median(cp))} | {sum(r['engine_physical_collisions'] for r in rs)} | "
                   f"{sh if 'shield' in lab else '—'} | {sup if 'R+S+D' in lab else '—'} |")  # fmt: skip
    # planner
    out += ["", "## T3. By planner (main runs)", "",
            "| Planner | Runs | All delivered | Completion (engine): median [min] | Planner calls (engine): median | Dashboard ms per step: median |",
            "|---|---:|---:|---|---:|---:|"]  # fmt: skip
    for p in ("astar", "rrtstar"):
        rs = [r for r in main if r["planner"] == p]
        if rs:
            comp = [r["engine_completion_rate"] for r in rs]
            out.append(f"| {PNAME[p]} | {len(rs)} | {sum(r['end'] == 'completed' for r in rs)} | "
                       f"{f2(statistics.median(comp))} [{f2(min(comp))}] | "
                       f"{statistics.median(r['engine_planner_calls'] for r in rs):.0f} | "
                       f"{f2(statistics.median(r['dashboard_mean_step_ms'] for r in rs))} |")  # fmt: skip
    out += ["", "Dashboard ms per step: the dashboard session's wall time (engine step plus frame "
            "building) on one laptop, power state as recorded per session; not NFR-PERF evidence.", ""]  # fmt: skip
    # per-scenario completion matrix
    out += ["## T4. Completion (engine) per scenario and setting", "",
            "Each cell: the four planner × allocator runs (A\\* auction, A\\* sequential, RRT\\* auction, "
            "RRT\\* sequential), delivered ÷ released. — : not run (redundant; see T1).", ""]  # fmt: skip
    for sc in plan["scenarios"]:
        out += [f"**{scen_name(sc)}**", "", "| Setting | A\\*/auction | A\\*/seq. | RRT\\*/auction | RRT\\*/seq. |",
                "|---|---:|---:|---:|---:|"]  # fmt: skip
        for lab, *_ in SETTINGS:
            cells = []
            for p, a in COMBOS:
                hit = [r for r in rows if r["kind"] in ("main", "check-obstacle-free-shield", "check-baseline-shield")
                       and r["scenario"] == sc and r["setting"] == lab and r["planner"] == p and r["allocator"] == a]  # fmt: skip
                cells.append(
                    f"{hit[0]['engine_tasks_delivered']}/{hit[0]['engine_tasks_released']}" if hit else "—"
                )  # fmt: skip
            out.append(f"| {lab} | " + " | ".join(cells) + " |")
        out.append("")
    # integrity
    out += ["## T5. Integrity, sample checks and determinism", "",
            f"- Runs whose per-run checks passed: {sum(r['run_checks_ok'] for r in rows)} / {len(rows)}.",
            f"- Runs whose trace recomputation matched the engine and whose file hashes matched: "
            f"{sum(r['trace_crosscheck_ok'] for r in rows)} / {len(rows)}.",
            f"- Physical collisions over all runs (engine): {sum(r['engine_physical_collisions'] for r in rows)}.",
            "", "| Check | Run | Compared with | Shield interventions | Identical |", "|---|---|---|---:|---|"]  # fmt: skip
    for x in verify["checks"]:
        same = x["step_records_identical_except_shield_field"] and x["engine_core_identical"]
        out.append(f"| {x['kind']} | `{x['id']}` | `{x['compare_with']}` | {x['shield_interventions']} | "
                   f"{'yes' if same else 'NO'} |")  # fmt: skip
    for x in verify["repeats"]:
        out.append(f"| determinism repeat | `{x['id']}` | the same configuration | — | "
                   f"{'byte-identical trace' if x['trace_identical'] else 'NO'} |")  # fmt: skip
    return "\n".join(out) + "\n"


# ====================================================================== figures
def heat(v: float, lo: float, hi: float) -> str:
    t = 0.0 if hi <= lo else min(1.0, max(0.0, (v - lo) / (hi - lo)))
    return BLUE[round(t * (len(BLUE) - 1))]


def fig_matrix(plan: dict[str, Any], rows: list[dict[str, Any]], key: str, title: str,
               subtitle: str, lo: float, hi: float, digits: int) -> str:  # fmt: skip
    scen = plan["scenarios"]
    labs = [lab for lab, *_ in SETTINGS]
    fig = Figure(1180, 640, title, subtitle)
    short = [lab.replace(" + shield", "\n+ shield").replace(" R+S+D", "\nR+S+D") for lab in labs]
    y0 = 84
    ax = fig.add(
        Axes(250, y0, 900, len(scen) * 26, xcats=short, ycats=[scen_name(s) for s in scen])
    )
    cw, ch = 900 / len(labs), 26
    for i, sc in enumerate(scen):
        for j, lab in enumerate(labs):
            rs = [
                r
                for r in rows
                if r["kind"] != "repeat" and r["scenario"] == sc and r["setting"] == lab
            ]
            x, y = 250 + cw * j, y0 + ch * i
            if not rs:
                ax.parts.append(f'<rect x="{x + 1:.1f}" y="{y + 1:.1f}" width="{cw - 2:.1f}" height="{ch - 2}" '
                                f'fill="{SURFACE}" stroke="#d9d8d3" stroke-dasharray="3 2"><title>{scen_name(sc)} · {lab}: not run (redundant)</title></rect>')  # fmt: skip
                continue
            vals = [float(r[key]) for r in rs]
            v = statistics.mean(vals)
            col = heat(v, lo, hi)
            dark = BLUE.index(col) >= 7
            sample = all(r["kind"] != "main" for r in rs)  # sample-check runs only: no 4-run mean
            runs = "; ".join(
                f"{PNAME[r['planner']]}/{r['allocator']} {float(r[key]):.{digits}f}" for r in rs
            )
            ax.parts.append(f'<rect x="{x + 1:.1f}" y="{y + 1:.1f}" width="{cw - 2:.1f}" height="{ch - 2}" rx="2" '
                            + (f'fill="{SURFACE}" stroke="{col}" stroke-width="2">' if sample else f'fill="{col}">')
                            + f'<title>{scen_name(sc)} · {lab}: {"sample-check run(s) only, " if sample else ""}mean {v:.{digits}f} over {len(rs)} run(s) ({runs})</title></rect>')  # fmt: skip
            ax.parts.append(f'<text x="{x + cw / 2:.1f}" y="{y + 17:.1f}" text-anchor="middle" font-size="10" '
                            f'fill="{"#ffffff" if dark and not sample else TEXT}"{" font-style=\"italic\"" if sample else ""}>{v:.{digits}f}</text>')  # fmt: skip
    fig.notes = ["Each cell: the mean over the planner × allocator runs of that cell (usually 4: A*/RRT* × "
                 "auction/sequential), one seed (10 020) each; hover a cell for the individual runs. Dashed "
                 "cells were not run (redundant). Outlined cells (italic values) hold only sample-check runs (one or two "
                 "runs: Baseline + shield, and shield settings on obstacle-free maps); they are not means over the four "
                 "planner × allocator runs and must not be compared with the filled cells. Descriptive only."]  # fmt: skip
    return fig.svg()


def fig_planners(rows: list[dict[str, Any]]) -> str:
    """A* against RRT* for the same scenario, allocator and setting (paired by configuration)."""
    by: dict[tuple[str, str, str], dict[str, float]] = defaultdict(dict)
    fam: dict[tuple[str, str, str], str] = {}
    for r in rows:
        if r["kind"] == "main":
            k = (r["scenario"], r["allocator"], r["setting"])
            by[k][r["planner"]] = r["engine_completion_rate"]
            fam[k] = r["controller"]
    fig = Figure(760, 620, "Completion: A* against RRT* (paired configurations)",
                 "Each marker: one scenario × allocator × controller setting, run once with each planner "
                 "(seed 10 020). Points below the diagonal completed less with RRT*.")  # fmt: skip
    fig.legend = [(FAMILY_NAME[f], FAMILY_COLOUR[f], FAMILY_SHAPE[f]) for f in FAMILY_NAME]
    ax = fig.add(Axes(90, 110, 560, 420, xlim=(0, 1.02), ylim=(0, 1.02), xlabel="Completion with A* (engine)",
                      ylabel="Completion with RRT* (engine)"))  # fmt: skip
    ax.line([0, 1.02], [0, 1.02], NEUTRAL[2], width=1.2, dash="4 3")
    for k, v in sorted(by.items()):
        if "astar" in v and "rrtstar" in v:
            f = fam[k]
            ax.point(v["astar"], v["rrtstar"], FAMILY_COLOUR[f], shape=FAMILY_SHAPE[f], r=4.5,
                     title=f"{scen_name(k[0])} · {k[1]} · {k[2]}: A* {v['astar']:.3f}, RRT* {v['rrtstar']:.3f}")  # fmt: skip
    fig.notes = ["Markers overlap where several configurations give the same pair (many at 1.0, 1.0); the "
                 "per-run values are in runs.csv. Single seed: not a planner comparison in the statistical sense."]  # fmt: skip
    return fig.svg()


def fig_shield(rows: list[dict[str, Any]]) -> str:
    """Robot–obstacle conflicts with and without the shield, paired by configuration."""
    idx = {r["run_id"]: r for r in rows}
    pts = []
    for r in rows:
        if r["kind"] == "main" and r["shield"] and r["controller"] != "baseline":
            twin = idx.get(r["run_id"].replace("__shield-on__", "__shield-off__"))
            if twin:
                ro = lambda x: x["engine_conflicts_ROv"] + x["engine_conflicts_ROs"]  # noqa: E731
                pts.append((ro(twin), ro(r), r))
    hi = max([1] + [max(a, b) for a, b, _ in pts]) * 1.08
    fig = Figure(760, 620, "Robot–obstacle conflicts with and without the predictive shield",
                 "Each marker: one configuration (scenario with moving obstacles, planner, allocator, "
                 "controller, R+S+D) run with the shield off and on (seed 10 020). Below the diagonal: "
                 "fewer robot–obstacle conflicts with the shield.")  # fmt: skip
    fig.legend = [
        (FAMILY_NAME[f], FAMILY_COLOUR[f], FAMILY_SHAPE[f]) for f in FAMILY_NAME if f != "baseline"
    ]
    ax = fig.add(Axes(90, 120, 560, 410, xlim=(0, hi), ylim=(0, hi),
                      xlabel="Proposed RO conflicts, shield off (engine)", ylabel="Proposed RO conflicts, shield on (engine)"))  # fmt: skip
    ax.line([0, hi], [0, hi], NEUTRAL[2], width=1.2, dash="4 3")
    for a, b, r in pts:
        f = r["controller"]
        ax.point(a, b, FAMILY_COLOUR[f], shape=FAMILY_SHAPE[f], r=4.5,
                 title=f"{scen_name(r['scenario'])} · {PNAME[r['planner']]}/{r['allocator']} · {r['setting']}: off {a}, on {b}")  # fmt: skip
    fig.notes = ["RO = robot–obstacle vertex + swap conflicts proposed to the arbiter (every one is cancelled "
                 "before motion). Baseline omitted: its shield runs are sample checks (T5). Overlapping markers "
                 "hide counts; per-run values are in runs.csv."]  # fmt: skip
    return fig.svg()


# ====================================================================== curation
def curated(plan: dict[str, Any], rows: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """45 = 15 scenarios × 3 fixed picks, chosen by rule (not by result)."""
    ids = {r["run_id"] for r in rows}
    twin = {x["id"]: x["same_as"] for x in plan["not_run"]}
    third = [("madql", 2), ("ippo", 3), ("reference", None)]
    picks = []
    for k, sc in enumerate(plan["scenarios"]):
        s = sc.replace("level:", "level-") if sc.startswith("level:") else Path(sc).stem
        c3, p3 = third[k % 3]
        ctrl3 = c3 if p3 is None else f"{c3}-p{p3}"
        for why, rid in (
            ("baseline, A*, auction", f"{s}__astar__auction__baseline__rsd-off__shield-off__s10020"),
            ("MAPPO with R+S+D and the shield, A*, auction", f"{s}__astar__auction__mappo-p3__rsd-on__shield-on__s10020"),
            (f"{ctrl3}, RRT*, sequential", f"{s}__rrtstar__sequential__{ctrl3}__rsd-off__shield-off__s10020"),
        ):  # fmt: skip
            if (
                rid not in ids and rid in twin
            ):  # redundant on an obstacle-free map: its executed twin
                rid, why = (
                    twin[rid],
                    why.replace(" and the shield", "")
                    + " (shield-off twin; shield redundant here)",
                )
            if rid in ids:
                picks.append((rid, why))
    return picks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--campaign", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--curate-to", type=Path, default=None)
    a = ap.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import campaign

    a.out.mkdir(parents=True, exist_ok=False)
    plan, rows = build_rows(a.campaign)
    ver = campaign.verify(a.campaign)
    write_csv(a.out / "runs.csv", rows)
    (a.out / "verify.json").write_text(json.dumps(ver, indent=1) + "\n", "utf-8")
    (a.out / "tables.md").write_text(tables(plan, rows, ver), "utf-8")
    figs = {
        "f1_completion_matrix.svg": fig_matrix(plan, rows, "engine_completion_rate",
            "Completion (delivered ÷ released) per scenario and controller setting",
            "Browser-dashboard campaign, engine-reported, one seed per run.", 0.0, 1.0, 2),
        "f2_conflicts_matrix.svg": fig_matrix(plan, rows, "engine_conflicts_per_100_robot_steps",
            "Proposed conflicts per 100 robot-steps per scenario and controller setting",
            "Browser-dashboard campaign, engine-reported, one seed per run; darker = more conflicts.",
            0.0, max(r["engine_conflicts_per_100_robot_steps"] for r in rows), 1),
        "f3_astar_vs_rrtstar.svg": fig_planners(rows),
        "f4_shield_ro_conflicts.svg": fig_shield(rows),
    }  # fmt: skip
    for name, svg in figs.items():
        (a.out / name).write_text(svg, "utf-8")
    picks = curated(plan, rows)
    idx = {r["run_id"]: r for r in rows}
    man = []
    for rid, why in picks:
        r = idx[rid]
        man.append({"file": f"{rid}.png", "selection_rule": why, **{k: r[k] for k in (
            "run_id", "scenario", "planner", "allocator", "controller", "policy_seed", "rsd", "shield", "seed",
            "end", "engine_steps", "engine_tasks_delivered", "engine_tasks_released", "engine_conflicts_total",
            "engine_physical_collisions", "screenshot_sha256", "trace_sha256", "session")},
            "local_run_folder": f"results/evidence/dashboard_campaign/runs/{rid}/"})  # fmt: skip
    write_csv(a.out / "curated_manifest.csv", man)
    if a.curate_to is not None:
        a.curate_to.mkdir(parents=True, exist_ok=True)
        for m in man:
            dst = a.curate_to / m["file"]
            if dst.exists():
                raise FileExistsError(dst)
            shutil.copyfile(a.campaign / "runs" / m["run_id"] / "screenshot.png", dst)
            if sha256(dst) != m["screenshot_sha256"]:
                raise RuntimeError(f"copy mismatch: {dst}")
        write_csv(a.curate_to / "manifest.csv", man)
    print(json.dumps({"runs": len(rows), "run_checks_ok": sum(r["run_checks_ok"] for r in rows),
                      "trace_crosscheck_ok": sum(r["trace_crosscheck_ok"] for r in rows),
                      "curated": len(man), "all_repeats_identical": ver["all_repeats_identical"],
                      "all_checks_identical": ver["all_checks_identical"]}, indent=1))  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
