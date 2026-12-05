"""Browser-dashboard experiment campaign (Issue #8 follow-up, approved 2026-12-05).

Every configuration is run in the real browser dashboard (``python -m robocoord dashboard``),
operated with the page's own controls in a headless Microsoft Edge or Google Chrome over the
DevTools protocol. For each run, the driver:

1. sets the scenario, seed, planner, allocator, controller, policy, R+S+D, shield and **Record
   trace** controls, and checks the page's own ``currentConfig()``;
2. sets the speed to maximum, clicks **Apply and start from t = 0**, then **Play**;
3. waits for the dashboard to report the end of the episode (all delivered, or horizon);
4. captures the full page, and reads what the page shows: the final state, the engine summary,
   the counters derived from the step records, the KPI cards as displayed, and the dashboard's
   own *Session runs* entry;
5. copies the trace the dashboard recorded into the run's folder at once;
6. checks the run (below) and moves the folder from ``staging/`` to ``runs/<run id>/``.

Usage, from the repository root, with the project's virtual environment::

    python tools/dashboard_campaign/campaign.py plan   --out results/evidence/dashboard_campaign
    python tools/dashboard_campaign/campaign.py run    --out ... [--batch NAME ...] [--only ID ...]
    python tools/dashboard_campaign/campaign.py status --out ...
    python tools/dashboard_campaign/campaign.py verify --out ...

**Reliability.**
- Resumable: a run with ``runs/<id>/run.json`` is never repeated or overwritten.
- Atomic: a run is assembled in ``staging/`` and renamed into ``runs/`` only when complete.
- Nothing is deleted. A failed or mismatching attempt is kept in ``failed/``, and the driver stops
  (exit code 3).
- **Trace names:** the dashboard names traces by second, controller, planner and seed, so two
  recordings in one second can collide (``docs/03`` §5.9). The driver therefore starts at most one
  recording per second, refuses a reported trace name that already existed, and copies the trace
  under the run's full configuration at once.

**Checks per run** (any failure stops the campaign):
- the dashboard reports the requested configuration;
- the episode ended (completed or horizon), with no error banner and no page error;
- the record-derived counters equal the engine summary (released, delivered, conflicts in total and
  by type, planner calls, shield interventions, supervisor changes);
- the Session-runs entry matches;
- the trace is new, complete (header, one step record per step, summary), and its summary equals
  the engine's numbers;
- the screenshot is a PNG of the expected width.

The matrix and its exclusions come from the dashboard's own catalogue (``build_options``) and the
committed policies (``models/manifest.json``). Campaign approved by the student: committed policies
only, sample checks for redundant combinations, seed 10 020, a single-seed demonstration.
"""

from __future__ import annotations

import argparse
import contextlib
import ctypes
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cdp

SEED = 10_020
PLANNERS = ("astar", "rrtstar")
ALLOCATORS = ("auction", "sequential")
COMBOS = [(p, a) for p in PLANNERS for a in ALLOCATORS]
LEARNED = ("madql", "mappo", "ippo")
WIDTH, HEIGHT = 1680, 1050
LOAD_TIMEOUT = 180.0
EPISODE_TIMEOUT = 1800.0
PLAN_FILE = "plan.json"

# Determinism repeats (the approved 10): (scenario, planner, allocator, controller, rsd, shield).
REPEATS = [
    ("level:full", "astar", "auction", "baseline", False, False),
    ("level:full", "rrtstar", "sequential", "mappo", True, True),
    ("level:obstacles", "astar", "auction", "madql", False, True),
    ("configs/scenarios/data_maze.toml", "astar", "sequential", "ippo", True, False),
    ("configs/scenarios/data_nyc.toml", "rrtstar", "auction", "reference", False, True),
    ("configs/scenarios/planning_detour.toml", "astar", "auction", "baseline", False, False),
    ("configs/scenarios/preemption.toml", "rrtstar", "sequential", "madql", True, False),
    ("configs/scenarios/rooms_dynamic.toml", "astar", "auction", "mappo", False, True),
    ("configs/scenarios/random_warehouse.toml", "rrtstar", "auction", "ippo", False, False),
    ("configs/scenarios/shield_corridor.toml", "astar", "sequential", "reference", False, True),
]


# ====================================================================== plan
def settings() -> list[tuple[str, bool, bool]]:
    """The 16 controller and execution-layer settings: (controller, R+S+D, shield)."""
    out = [(c, False, sh) for c in ("baseline", "reference") for sh in (False, True)]
    out += [(c, rsd, sh) for c in LEARNED for rsd in (False, True) for sh in (False, True)]
    return out


def scenario_slug(value: str) -> str:
    return value.replace("level:", "level-") if value.startswith("level:") else Path(value).stem


def run_id(scenario: str, planner: str, allocator: str, controller: str, policy: int | None,
           rsd: bool, shield: bool, seed: int = SEED, repeat: bool = False) -> str:  # fmt: skip
    ctrl = controller if policy is None else f"{controller}-p{policy}"
    rid = (
        f"{scenario_slug(scenario)}__{planner}__{allocator}__{ctrl}"
        f"__rsd-{'on' if rsd else 'off'}__shield-{'on' if shield else 'off'}__s{seed}"
    )
    return rid + "__repeat" if repeat else rid


def committed_policies(manifest: Path = Path("models/manifest.json")) -> dict[str, int]:
    """Training seed of the one committed policy per learned family (ADR-9)."""
    models = json.loads(manifest.read_text("utf-8"))["models"]
    out: dict[str, int] = {}
    for m in models:
        if m["family"] in out:
            raise ValueError(f"more than one committed {m['family']} policy")
        if not Path(m["file"]).is_file():
            raise FileNotFoundError(m["file"])
        out[m["family"]] = int(m["training_seed"])
    if set(out) != set(LEARNED):
        raise ValueError(f"committed policies {sorted(out)}; expected {sorted(LEARNED)}")
    return out


def build_plan(
    options: dict[str, Any], policies: dict[str, int], seed: int = SEED
) -> dict[str, Any]:
    """The approved matrix from the dashboard's catalogue. Pure: no I/O."""
    scenarios = [s for s in options["scenarios"] if s.get("available")]
    unavailable = [
        {"scenario": s["value"], "reason": s.get("reason")}
        for s in options["scenarios"]
        if not s.get("available")
    ]
    obstacle_free = [s["value"] for s in scenarios if s["info"]["dynamic_obstacles"] == 0]
    sets = settings()
    shield_on = [x for x in sets if x[2]]
    runs: list[dict[str, Any]] = []
    not_run: list[dict[str, Any]] = []

    def entry(sc: str, p: str, a: str, c: str, rsd: bool, sh: bool, kind: str,
              compare: str | None = None, repeat: bool = False) -> dict[str, Any]:  # fmt: skip
        pol = policies[c] if c in LEARNED else None
        return {
            "id": run_id(sc, p, a, c, pol, rsd, sh, seed, repeat),
            "kind": kind,
            "batch": scenario_slug(sc),
            "config": {
                "scenario": sc,
                "seed": seed,
                "planner": p,
                "allocator": a,
                "controller": c,
                "policy_seed": pol,
                "supervisor": rsd,
                "shield": sh,
                "record": True,
            },
            "compare_with": compare,
        }

    # sample checks: obstacle-free scenarios (shield on) and baseline + shield elsewhere
    sample_free: dict[tuple[str, str, str, str, bool], str] = {}
    for i, sc in enumerate(obstacle_free):
        for j in (0, 1):
            k = (2 * i + j) % len(shield_on)
            c, rsd, _ = shield_on[k]
            p, a = COMBOS[(2 * i + j) % len(COMBOS)]
            sample_free[(sc, p, a, c, rsd)] = "check-obstacle-free-shield"
    others = [s["value"] for s in scenarios if s["value"] not in obstacle_free]
    sample_base = {(sc, *COMBOS[k % len(COMBOS)]) for k, sc in enumerate(others)}

    for s in scenarios:
        sc = s["value"]
        main: list[dict[str, Any]] = []
        checks: list[dict[str, Any]] = []
        for p, a in COMBOS:
            for c, rsd, sh in sets:
                twin = entry(sc, p, a, c, rsd, False, "main")["id"]
                if sh and sc in obstacle_free:
                    if (sc, p, a, c, rsd) in sample_free:
                        checks.append(
                            entry(sc, p, a, c, rsd, sh, sample_free[(sc, p, a, c, rsd)], twin)
                        )
                    else:
                        e = entry(sc, p, a, c, rsd, sh, "not-run")
                        not_run.append({"id": e["id"], "reason": "obstacle-free scenario: the "
                                        "shield has no obstacle to act on; represented by the "
                                        "sample checks", "same_as": twin})  # fmt: skip
                elif sh and c == "baseline":
                    if (sc, p, a) in sample_base:
                        checks.append(entry(sc, p, a, c, rsd, sh, "check-baseline-shield", twin))
                    else:
                        e = entry(sc, p, a, c, rsd, sh, "not-run")
                        not_run.append({"id": e["id"], "reason": "baseline + shield: the shield "
                                        "is expected not to intervene for the baseline (model "
                                        "§12 G42); represented by the sample checks",
                                        "same_as": twin})  # fmt: skip
                else:
                    main.append(entry(sc, p, a, c, rsd, sh, "main"))
        reps = [
            entry(sc, p, a, c, rsd, sh, "repeat", entry(sc, p, a, c, rsd, sh, "main")["id"], True)
            for (rsc, p, a, c, rsd, sh) in REPEATS
            if rsc == sc
        ]
        runs += main + checks + reps
    ids = [r["id"] for r in runs]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate run ids")
    main_ids = {r["id"] for r in runs if r["kind"] == "main"}
    for r in runs:
        if r["kind"] != "main" and r["compare_with"] not in main_ids:
            raise ValueError(f"{r['id']}: comparison run {r['compare_with']} is not executed")
    for i, r in enumerate(runs):
        r["order"] = i
    kinds = Counter(r["kind"] for r in runs)
    return {
        "seed": seed,
        "policies": policies,
        "scenarios": [s["value"] for s in scenarios],
        "obstacle_free": obstacle_free,
        "unavailable_scenarios": unavailable,
        "valid_combinations": len(scenarios) * len(COMBOS) * len(sets),
        "counts": {**kinds, "total": len(runs), "not_run_redundant": len(not_run)},
        "excluded_by_rule": [
            "R+S+D with the baseline or the reference follower (the dashboard refuses it: "
            "learned controllers only)",
            "controllers follow, scripted, random and stay; the deadlock-resolver and "
            "endpoint-recovery switches (only `simulate` offers them; the dashboard does not)",
            "held-out test seeds (refused by the dashboard)",
            "policies that are not committed (training seeds other than "
            + ", ".join(f"{k} {v}" for k, v in sorted(policies.items()))
            + "; not reproducible from a clean clone)",
        ],
        "runs": runs,
        "not_run": not_run,
    }


# ====================================================================== helpers
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_digest(root: Path) -> str:
    """SHA-256 over the relative paths and bytes of every file under ``root`` (no caches)."""
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            h.update(p.relative_to(root).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def power_state() -> str:
    if sys.platform != "win32":
        return "unknown"

    class SystemPowerStatus(ctypes.Structure):
        _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                    ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                    ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]  # fmt: skip

    st = SystemPowerStatus()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)):  # type: ignore[attr-defined]
        return "unknown"
    return {0: "battery", 1: "mains"}.get(st.ACLineStatus, "unknown")


def write_json(path: Path, obj: Any) -> None:
    """Write a new file; never replaces an existing one."""
    with open(path, "x", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=1, sort_keys=False, default=str)
        f.write("\n")


def append_jsonl(path: Path, obj: Any) -> None:
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, default=str) + "\n")


def read_trace(path: Path) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


# ====================================================================== page actions
SET_CONFIG = """
(() => {
  const c = %s, set = (id, v) => { const e = $(id); e.value = String(v); e.dispatchEvent(new Event("change")); return e.value === String(v); };
  const tog = (id, v) => { const e = $(id); if (e.checked !== v) e.click(); return e.checked === v; };
  document.querySelector('.tab[data-tab="sim"]').click();
  document.querySelector('#src-seg button[data-src="live"]').click();
  const ok = [set("sel-scenario", c.scenario)];
  $("inp-seed").value = String(c.seed);
  ok.push(set("sel-planner", c.planner), set("sel-allocator", c.allocator), set("sel-controller", c.controller));
  if (c.policy_seed !== null) ok.push(set("sel-policy", c.policy_seed));
  ok.push(tog("tg-rsd", c.supervisor), tog("tg-shield", c.shield), tog("tg-record", c.record));
  const r = $("rng-speed"); r.value = "31"; r.dispatchEvent(new Event("input")); r.dispatchEvent(new Event("change"));
  return { ok, page: currentConfig(), speed_label: $("speed-val").textContent };
})()
"""

COLLECT = """
(async () => {
  const st = S.last, runs = await API.runs();
  const banner = $("banner").className.includes("hidden") ? null : $("banner").textContent;
  return {
    mode: st.mode, status: st.status, error: st.error, running: st.running, speed: st.speed,
    t: st.frame.t, max_steps: st.frame.max_steps, config: st.config, metrics: st.metrics,
    flags_last_step: st.flags, robot_stats: st.robot_stats,
    status_label: $("hdr-status").textContent, step_label: $("hdr-step").textContent,
    kpis: [...document.querySelectorAll("#kpis .kpi")].map(k => ({
      name: k.querySelector(".k").textContent, value: k.querySelector(".v").textContent,
      sub: k.querySelector(".s") ? k.querySelector(".s").textContent : null })),
    series_len: S.series.length, last_index: st.last_index, events_received: S.events.length,
    runs_count: runs.length, run_entry: runs[runs.length - 1] || null, banner,
    page_errors: window.__campaign_errors.slice(),
  };
})()
"""


class Campaign:
    def __init__(self, out: Path, port: int, browser: str | None) -> None:
        self.out = out
        self.plan = json.loads((out / PLAN_FILE).read_text("utf-8"))
        self.port = port
        self.browser_path = cdp.find_browser(browser)
        for d in ("runs", "staging", "failed", "sessions", "logs"):
            (out / d).mkdir(exist_ok=True)
        self.last_stamp = ""
        self.session = time.strftime("%Y%m%d-%H%M%S")

    def done(self) -> set[str]:
        return {p.parent.name for p in (self.out / "runs").glob("*/run.json")}

    # ------------------------------------------------------------------ one run
    def run_one(self, br: cdp.Browser, r: dict[str, Any]) -> dict[str, Any]:
        c = r["config"]
        stage = self.out / "staging" / f"{r['id']}__{time.strftime('%Y%m%d-%H%M%S')}"
        stage.mkdir()
        rec: dict[str, Any] = {"id": r["id"], "kind": r["kind"], "batch": r["batch"],
                               "compare_with": r["compare_with"], "requested": c,
                               "session": self.session, "issues": []}  # fmt: skip
        issues: list[str] = rec["issues"]
        t_start = time.time()
        rec["started"] = time.strftime("%Y-%m-%d %H:%M:%S")
        try:
            got = br.evaluate(SET_CONFIG % json.dumps(c))
            rec["page_config_before_apply"] = got["page"]
            want = {**c, "policy_seed": c["policy_seed"] or 1}
            if not all(got["ok"]) or got["page"] != want:
                issues.append(f"the page did not accept the configuration: {got}")
                raise RuntimeError("configuration not accepted")
            # trace names have one-second resolution: start in a new second (see the docstring)
            while time.strftime("%Y%m%d-%H%M%S") <= self.last_stamp:
                time.sleep(0.05)
            before = {p.name for p in Path("results/dashboard/traces").glob("*.jsonl")}
            epoch0 = br.evaluate("S.last ? S.last.epoch : -1")
            errs0 = br.evaluate("window.__campaign_errors.length")
            br.evaluate('$("btn-load").click()')
            br.wait_for(
                f'!$("btn-load").disabled && ((S.last && S.last.mode === "live" && S.last.epoch > {epoch0} '
                '&& S.last.frame && S.last.frame.t === 0) || !$("banner").className.includes("hidden"))',
                LOAD_TIMEOUT,
            )
            banner = br.evaluate(
                '$("banner").className.includes("hidden") ? null : $("banner").textContent'
            )
            if banner:
                issues.append(f"banner after Apply: {banner}")
                raise RuntimeError(banner)
            trace_rel = br.evaluate("S.last.config.record")
            if not trace_rel:
                issues.append("no trace recorded")
                raise RuntimeError("no trace path")
            trace_src = Path(trace_rel)
            self.last_stamp = trace_src.name[:15]
            if trace_src.name in before:
                issues.append(f"trace name collision: {trace_src.name} existed before this run")
                raise RuntimeError("trace name collision")
            br.wait_for("S.last.speed === 0", 10)
            t_play = time.time()
            br.evaluate('$("btn-play").click()')
            br.wait_for(
                '["completed", "horizon", "error"].includes(S.last.status)', EPISODE_TIMEOUT, 0.5
            )
            # let the page receive the last deltas and draw its final charts
            br.wait_for("!S.last.running && S.series.length === S.last.last_index + 1", 30)
            time.sleep(0.8)
            rec["episode_wall_s"] = round(time.time() - t_play, 3)
            png = br.screenshot_full_page()
            (stage / "screenshot.png").write_bytes(png)
            page = br.evaluate(COLLECT)
            page["page_errors"] = page["page_errors"][errs0:]
            rec["page"] = page
            if trace_src.is_file():
                shutil.copyfile(trace_src, stage / "trace.jsonl")
                rec["trace_source"] = trace_src.as_posix()
                rec["trace_source_sha256"] = sha256(trace_src)
            else:
                issues.append(f"trace file missing: {trace_src}")
            issues += check_run(c, page, stage, png)
        except Exception as exc:  # recorded, then the campaign stops
            rec["exception"] = f"{type(exc).__name__}: {exc}"
            if not issues:
                issues.append(rec["exception"])
        rec["wall_s"] = round(time.time() - t_start, 3)
        rec["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
        for name in ("screenshot.png", "trace.jsonl"):
            f = stage / name
            rec[f"{name.split('.')[0]}_sha256"] = sha256(f) if f.is_file() else None
            rec[f"{name.split('.')[0]}_bytes"] = f.stat().st_size if f.is_file() else None
        rec["ok"] = not issues
        write_json(stage / "run.json", rec)
        target = (
            self.out / ("runs" if rec["ok"] else "failed") / (r["id"] if rec["ok"] else stage.name)
        )
        os.rename(stage, target)
        append_jsonl(self.out / "progress.jsonl", {k: rec.get(k) for k in (
            "id", "kind", "ok", "started", "finished", "wall_s", "episode_wall_s", "issues")} | {
            "status": (rec.get("page") or {}).get("status"), "t": (rec.get("page") or {}).get("t"),
            "session": self.session})  # fmt: skip
        return rec

    # ------------------------------------------------------------------ session
    def run(self, batches: list[str] | None, only: list[str] | None, limit: int | None) -> int:
        todo = [
            r
            for r in self.plan["runs"]
            if (not batches or r["batch"] in batches) and (not only or r["id"] in only)
        ]
        done = self.done()
        pending = [r for r in todo if r["id"] not in done]
        if limit is not None:
            pending = pending[:limit]
        print(f"selected {len(todo)} runs, {len(todo) - len(pending)} already done or not "
              f"selected by --limit, {len(pending)} to run", flush=True)  # fmt: skip
        if not pending:
            return 0
        log = open(self.out / "logs" / f"server_{self.session}.log", "x", encoding="utf-8")  # noqa: SIM115
        server = subprocess.Popen(
            [sys.executable, "-m", "robocoord", "dashboard", "--no-browser", "--port", str(self.port)],
            stdout=log, stderr=subprocess.STDOUT, env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )  # fmt: skip
        url = f"http://127.0.0.1:{self.port}/"
        failures = 0
        try:
            for _ in range(300):
                with contextlib.suppress(OSError):
                    urllib.request.urlopen(url + "api/options", timeout=5).read()
                    break
                time.sleep(0.2)
            else:
                raise RuntimeError("the dashboard server did not start")
            with cdp.Browser(self.browser_path, WIDTH, HEIGHT) as br:
                br.navigate(url, settle=1.0)
                br.wait_for(
                    'typeof S !== "undefined" && S.opts !== null && $("sel-scenario").options.length > 0',
                    60,
                )
                write_json(
                    self.out / "sessions" / f"{self.session}.json", self.environment(br, pending)
                )
                t0 = time.time()
                for k, r in enumerate(pending, 1):
                    rec = self.run_one(br, r)
                    st = (rec.get("page") or {}).get("status")
                    t = (rec.get("page") or {}).get("t")
                    print(f"[{k}/{len(pending)}] {'ok ' if rec['ok'] else 'FAIL'} {r['id']} "
                          f"{st} t={t} {rec['wall_s']:.1f}s (elapsed {time.time() - t0:.0f}s)", flush=True)  # fmt: skip
                    if not rec["ok"]:
                        failures += 1
                        print("  issues: " + json.dumps(rec["issues"])[:2000], flush=True)
                        break
                self.export_session_runs(br)
        finally:
            server.terminate()
            try:
                server.wait(timeout=15)
            except subprocess.TimeoutExpired:
                server.kill()
            log.close()
        return 3 if failures else 0

    def export_session_runs(self, br: cdp.Browser) -> None:
        """The dashboard's own *Export JSON* (Session runs tab), copied into ``sessions/``."""
        try:
            br.evaluate("document.querySelector('.tab[data-tab=\"runs\"]').click()")
            br.evaluate('$("btn-export").click()')
            br.wait_for('$("banner").textContent.startsWith("Saved ")', 30)
            src = Path(br.evaluate('$("banner").textContent.slice(6)'))
            shutil.copyfile(src, self.out / "sessions" / f"{self.session}_session_runs.json")
            br.evaluate("document.querySelector('.tab[data-tab=\"sim\"]').click()")
        except Exception as exc:
            print(f"warning: session-runs export failed: {exc}", flush=True)

    def environment(self, br: cdp.Browser, pending: list[dict[str, Any]]) -> dict[str, Any]:
        import robocoord

        return {
            "session": self.session,
            "started": time.strftime("%Y-%m-%d %H:%M:%S"),
            "runs_selected": [r["id"] for r in pending],
            "python": sys.version,
            "platform": platform.platform(),
            "processor": platform.processor(),
            "power": power_state(),
            "robocoord_version": getattr(robocoord, "__version__", None),
            "src_tree_sha256": tree_digest(Path("src/robocoord")),
            "driver_sha256": {
                p.name: sha256(p) for p in sorted(Path(__file__).parent.glob("*.py"))
            },
            "plan_sha256": sha256(self.out / PLAN_FILE),
            "browser": br.version.get("Browser"),
            "browser_user_agent": br.version.get("User-Agent"),
            "viewport": [WIDTH, HEIGHT],
            "dashboard_command": f"python -m robocoord dashboard --no-browser --port {self.port}",
        }


# ====================================================================== checks
def _eq(issues: list[str], what: str, a: Any, b: Any) -> None:
    if a != b:
        issues.append(f"{what}: {a!r} != {b!r}")


def check_run(c: dict[str, Any], page: dict[str, Any], stage: Path, png: bytes) -> list[str]:
    issues: list[str] = []
    cfg, m = page["config"], page["metrics"]
    rec, eng = m["records"], m["engine"]
    learned = c["controller"] in LEARNED
    for k_req, k_page in (("scenario", "scenario"), ("seed", "seed"), ("planner", "planner"),
                          ("allocator", "allocator"), ("controller", "controller"),
                          ("supervisor", "rsd"), ("shield", "shield")):  # fmt: skip
        _eq(issues, f"config {k_page}", cfg.get(k_page), c[k_req])
    _eq(issues, "config policy_seed", cfg.get("policy_seed"), c["policy_seed"] if learned else None)
    _eq(
        issues,
        "deadlock resolver",
        cfg.get("deadlock_resolver"),
        c["controller"] == "baseline" or c["supervisor"],
    )
    if page["mode"] != "live" or page["status"] not in ("completed", "horizon"):
        issues.append(f"episode did not end normally: mode {page['mode']}, status {page['status']}")
    if page["error"] or page["banner"] or page["page_errors"]:
        issues.append(f"errors: {page['error']} | {page['banner']} | {page['page_errors']}")
    _eq(issues, "frame t = engine steps", page["t"], eng["steps"])
    if page["status"] == "horizon" and page["t"] != page["max_steps"]:
        issues.append(f"horizon reported at t = {page['t']} < {page['max_steps']}")
    if page["t"] > page["max_steps"]:
        issues.append(f"t = {page['t']} beyond the horizon {page['max_steps']}")
    _eq(issues, "released", rec["released"], eng["tasks_released"])
    _eq(issues, "delivered", rec["delivered"], eng["tasks_delivered"])
    _eq(issues, "conflicts", rec["conflicts_cum"], eng["conflicts_total"])
    _eq(
        issues,
        "conflicts by kind",
        {k: v for k, v in rec["by_kind_cum"].items() if v},
        {k: v for k, v in eng["conflicts"].items() if v},
    )
    _eq(issues, "planner calls", rec["planner_calls_cum"], eng["planner_calls"])
    _eq(
        issues,
        "shield interventions",
        rec["shield_cum"],
        (eng.get("shield") or {}).get("interventions", 0),
    )
    if c["shield"] != (eng.get("shield") is not None):
        issues.append(
            f"shield statistics present = {eng.get('shield') is not None}, configured = {c['shield']}"
        )
    if c["supervisor"]:
        sup = eng.get("supervisor") or {}
        _eq(issues, "supervisor changes", rec["supervisor_cum"], sup.get("modified_robot_steps"))
    elif eng.get("supervisor") is not None:
        issues.append("supervisor statistics present without R+S+D")
    if eng["physical_collisions"] != 0:
        issues.append(f"physical collisions: {eng['physical_collisions']}")
    e = page["run_entry"] or {}
    _eq(issues, "session-run trace", e.get("trace"), cfg.get("record"))
    for k_run, v in (("scenario", c["scenario"]), ("planner", c["planner"]), ("allocator", c["allocator"]),
                     ("controller", c["controller"]), ("rsd", c["supervisor"]), ("shield", c["shield"]),
                     ("steps", eng["steps"]), ("delivered", eng["tasks_delivered"]),
                     ("conflicts_total", eng["conflicts_total"]), ("planner_calls", eng["planner_calls"])):  # fmt: skip
        _eq(issues, f"session-run {k_run}", e.get(k_run), v)
    tr = stage / "trace.jsonl"
    if tr.is_file():
        lines = read_trace(tr)
        head, steps = lines[0], [x for x in lines if x.get("type") == "step"]
        summ = [x for x in lines if x.get("type") == "summary"]
        _eq(issues, "trace header type", head.get("type"), "header")
        _eq(issues, "trace header seed", head.get("seed"), c["seed"])
        _eq(issues, "trace step records", len(steps), eng["steps"])
        if len(summ) != 1:
            issues.append(f"trace has {len(summ)} summary records")
        else:
            sm = summ[0].get("metrics", {})
            for k in ("steps", "tasks_released", "tasks_delivered", "conflicts_total",
                      "physical_collisions", "completion_rate"):  # fmt: skip
                _eq(issues, f"trace summary {k}", sm.get(k), eng[k])
    if png[:8] != b"\x89PNG\r\n\x1a\n" or int.from_bytes(png[16:20], "big") != WIDTH:
        issues.append("screenshot is not a PNG of the expected width")
    return issues


# ====================================================================== verify
def _steps_without_shield(path: Path) -> list[dict[str, Any]]:
    out = []
    for x in read_trace(path):
        if x.get("type") == "step":
            out.append({k: v for k, v in x.items() if k != "shield"})
    return out


def verify(out: Path) -> dict[str, Any]:
    plan = json.loads((out / PLAN_FILE).read_text("utf-8"))
    runs = {
        p.parent.name: json.loads(p.read_text("utf-8")) for p in (out / "runs").glob("*/run.json")
    }
    res: dict[str, Any] = {"planned": len(plan["runs"]), "completed": len(runs), "missing": [],
                           "not_ok": [], "repeats": [], "checks": []}  # fmt: skip
    for r in plan["runs"]:
        if r["id"] not in runs:
            res["missing"].append(r["id"])
            continue
        rec = runs[r["id"]]
        if not rec["ok"]:
            res["not_ok"].append(r["id"])
        if r["kind"] == "main" or r["compare_with"] not in runs:
            continue
        a, b = (
            out / "runs" / r["id"] / "trace.jsonl",
            out / "runs" / r["compare_with"] / "trace.jsonl",
        )
        ea = rec["page"]["metrics"]["engine"]
        eb = runs[r["compare_with"]]["page"]["metrics"]["engine"]
        core = ("steps", "tasks_released", "tasks_delivered", "conflicts_total", "conflicts",
                "physical_collisions", "makespan", "mean_flow_time", "planner_calls")  # fmt: skip
        same_core = all(ea[k] == eb[k] for k in core)
        if r["kind"] == "repeat":
            res["repeats"].append({"id": r["id"], "trace_identical": sha256(a) == sha256(b),
                                   "engine_core_identical": same_core})  # fmt: skip
        else:
            shield = ea.get("shield") or {}
            res["checks"].append({
                "id": r["id"], "kind": r["kind"], "compare_with": r["compare_with"],
                "shield_interventions": shield.get("interventions"),
                "step_records_identical_except_shield_field": _steps_without_shield(a) == _steps_without_shield(b),
                "engine_core_identical": same_core,
            })  # fmt: skip
    res["all_repeats_identical"] = all(x["trace_identical"] for x in res["repeats"])
    res["all_checks_identical"] = all(
        x["step_records_identical_except_shield_field"] and x["engine_core_identical"] and not x["shield_interventions"]
        for x in res["checks"]
    )  # fmt: skip
    return res


# ====================================================================== CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "run", "status", "verify"):
        sp = sub.add_parser(name)
        sp.add_argument("--out", type=Path, required=True)
        if name == "run":
            sp.add_argument("--batch", nargs="*", default=None, help="scenario batches (slugs)")
            sp.add_argument("--only", nargs="*", default=None, help="run ids")
            sp.add_argument("--limit", type=int, default=None)
            sp.add_argument("--port", type=int, default=8790)
            sp.add_argument("--browser", default=None)
    a = ap.parse_args(argv)
    if not Path("configs/scenarios").is_dir():
        print("run from the repository root", file=sys.stderr)
        return 2
    out: Path = a.out
    if a.cmd == "plan":
        from robocoord.dashboard.model import build_options

        plan = build_plan(build_options(), committed_policies())
        out.mkdir(parents=True, exist_ok=True)
        f = out / PLAN_FILE
        text = json.dumps(plan, indent=1) + "\n"
        if f.exists():
            if f.read_text("utf-8") != text:
                print(f"{f} exists and differs; not overwritten", file=sys.stderr)
                return 2
            print(f"{f} unchanged")
        else:
            with open(f, "x", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        print(json.dumps({k: plan[k] for k in ("scenarios", "obstacle_free", "unavailable_scenarios",
                                               "valid_combinations", "counts")}, indent=1))  # fmt: skip
        return 0
    if a.cmd == "status":
        plan = json.loads((out / PLAN_FILE).read_text("utf-8"))
        done = {p.parent.name for p in (out / "runs").glob("*/run.json")}
        per = Counter(r["batch"] for r in plan["runs"])
        got = Counter(r["batch"] for r in plan["runs"] if r["id"] in done)
        for b in per:
            print(f"{b:24s} {got[b]:4d} / {per[b]:4d}")
        print(f"{'total':24s} {len(done):4d} / {len(plan['runs']):4d}; failed attempts kept: "
              f"{sum(1 for _ in (out / 'failed').glob('*'))}")  # fmt: skip
        return 0
    if a.cmd == "verify":
        res = verify(out)
        print(json.dumps({k: v for k, v in res.items() if k not in ("missing",)} | {
            "missing": len(res["missing"])}, indent=1))  # fmt: skip
        return 0
    return Campaign(out, a.port, a.browser).run(a.batch, a.only, a.limit)


if __name__ == "__main__":
    raise SystemExit(main())
