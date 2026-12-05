"""NFR-PERF-2 benchmark: viewer step rate **with rendering** (Issue #8; needs the ``viz`` extra).

For every demo scenario (``configs/demo/demo_set.toml``) and every configuration of the matrix,
one episode runs in a headless :class:`robocoord.viz.app.Viewer` (one process, off-screen
1200 × 820 surface). Each measured step is one simulation step **plus** one full render of the
frame: the worst case of the interactive loop, which renders at most once per simulation step at
10 steps/s. Not included: copying the frame to the screen (``display.flip``) and window events.

Matrix per scenario (approved 2026-12-03): the 20 required combinations planner {A*, RRT*} ×
allocator {auction, sequential} × controller {baseline, reference, MADQL, MAPPO, IPPO}; R + S + D
for the three learned controllers (12); the predictive shield for every controller on A* with the
auction (5). Learned controllers use the median-validation policies (MADQL seed 2, MAPPO seed 3,
IPPO seed 3; protocol Revision 4 §2).

**Criterion (NFR-PERF-2, approved Q1):** episode-mean rate = steps / Σ(step + render time)
≥ 10 steps/s. Reported with it: median, p95 and maximum step time and the steps over 100 ms.
A run whose scenario data or checkpoint is missing is recorded as ``skipped`` with the reason,
never as run; an exception is recorded as ``error``. A run that exceeds ``--cap-s`` stops and is
recorded as ``capped`` with the steps it completed. Nothing is tuned for the target.

    python -m robocoord.viz.bench --out results/viz_bench/<run>
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

from robocoord.viz.frames import (
    ALLOCATORS,
    CONTROLLERS,
    DEMO_SET,
    PLANNERS,
    DemoEntry,
    load_demo_set,
    missing_checkpoint,
    missing_local_data,
)

TARGET = 10.0  # steps per second (NFR-PERF-2)
SLOW_MS = 100.0  # one step slower than the target rate
MEDIAN_SEED = {"madql": 2, "mappo": 3, "ippo": 3}
LEARNED = ("madql", "mappo", "ippo")
SIZE = (1200, 820)


@dataclass(frozen=True)
class Case:
    controller: str
    planner: str
    allocator: str
    supervisor: bool = False  # R + S + D (learned controllers only)
    shield: bool = False  # predictive shield

    @property
    def group(self) -> str:
        return "rsd" if self.supervisor else "shield" if self.shield else "required"

    def label(self) -> str:
        layers = (" +R+S+D" if self.supervisor else "") + (" +shield" if self.shield else "")
        return f"{self.controller} / {self.planner} / {self.allocator}{layers}"


def matrix(kind: str = "full") -> list[Case]:
    """``required`` (20) or ``full`` (20 + 12 R+S+D + 5 shield = 37) configurations."""
    req = [Case(c, p, a) for p in PLANNERS for a in ALLOCATORS for c in CONTROLLERS]
    if kind == "required":
        return req
    if kind != "full":
        raise ValueError(f"unknown matrix {kind!r}")
    rsd = [Case(c, p, a, supervisor=True) for p in PLANNERS for a in ALLOCATORS for c in LEARNED]
    shield = [Case(c, "astar", "auction", shield=True) for c in CONTROLLERS]
    return req + rsd + shield


def key(entry: DemoEntry, case: Case, max_steps: int | None) -> str:
    return json.dumps({"demo": entry.name, **asdict(case), "max_steps": max_steps}, sort_keys=True)


def stats(step_s: Sequence[float]) -> dict[str, Any]:
    if not step_s:
        return {"steps": 0}
    ms = np.asarray(step_s) * 1000.0
    total = float(np.sum(step_s))
    return {
        "steps": len(step_s),
        "total_s": total,
        "rate": len(step_s) / total if total > 0 else None,
        "median_ms": float(np.median(ms)),
        "p95_ms": float(np.percentile(ms, 95)),
        "max_ms": float(np.max(ms)),
        "over_100ms": int(np.sum(ms > SLOW_MS)),
    }


def run_case(entry: DemoEntry, case: Case, *, max_steps: int | None = None,
             cap_s: float = 900.0, size: tuple[int, int] = SIZE) -> dict[str, Any]:  # fmt: skip
    """One episode with rendering; never raises for missing inputs or episode failures."""
    base = {"demo": entry.name, "scenario": entry.scenario, "seed": entry.seed,
            "group": case.group, **asdict(case)}  # fmt: skip
    learned = case.controller in LEARNED
    policy_seed = MEDIAN_SEED.get(case.controller, 1)
    reason = missing_local_data(entry) or (
        missing_checkpoint(case.controller, policy_seed) if learned else None
    )
    if reason:
        return {**base, "status": "skipped", "reason": reason}
    from robocoord.viz.app import Viewer

    try:
        cfg = entry.config(planner=case.planner, allocator=case.allocator,
                           controller=case.controller, policy_seed=policy_seed,
                           supervisor=case.supervisor, shield=case.shield)  # fmt: skip
        v = Viewer(cfg, headless=True, size=size)
        v.render()  # initial frame (not timed): fonts and surfaces are set up here
        step_s: list[float] = []
        status, start = "ok", time.perf_counter()
        while not v.frame().done and (max_steps is None or len(step_s) < max_steps):
            t0 = time.perf_counter()
            v.step()
            v.render()
            step_s.append(time.perf_counter() - t0)
            if time.perf_counter() - start > cap_s:
                status = "capped"
                break
        f = v.frame()
        assert v.session is not None
        v.session.close()
        out = stats(step_s)
        return {**base, "status": status, "policy_seed": policy_seed if learned else None,
                "t_end": f.t, "done": f.done, "delivered": f.hud.get("delivered"),
                "released": f.hud.get("released"), **out,
                "meets_target": out.get("rate") is not None and out["rate"] >= TARGET}  # fmt: skip
    except Exception as exc:  # recorded, never counted as a run
        return {**base, "status": "error", "reason": f"{type(exc).__name__}: {exc}"}


def environment() -> dict[str, Any]:
    import pygame

    env: dict[str, Any] = {
        "python": sys.version,
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "cpu_count": os.cpu_count(),
        "numpy": np.__version__,
        "pygame_ce": pygame.version.ver,
        "sdl": ".".join(map(str, pygame.get_sdl_version())),
        "sdl_videodriver": os.environ.get("SDL_VIDEODRIVER"),
        "surface": list(SIZE),
    }
    try:
        import torch

        env["torch"], env["torch_threads"] = torch.__version__, torch.get_num_threads()
    except ImportError:
        env["torch"] = None
    if sys.platform == "win32":  # AC power or battery (affects timings)
        import ctypes

        class _Power(ctypes.Structure):
            _fields_ = [("ac", ctypes.c_byte), ("flag", ctypes.c_byte),
                        ("percent", ctypes.c_byte), ("r1", ctypes.c_byte),
                        ("life", ctypes.c_ulong), ("full", ctypes.c_ulong)]  # fmt: skip

        p = _Power()
        if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(p)):
            env["ac_power"] = {0: False, 1: True}.get(p.ac)
    return env


def summary(records: Sequence[dict[str, Any]]) -> str:
    ok = [r for r in records if r["status"] in ("ok", "capped")]
    below = [r for r in ok if not r.get("meets_target")]
    lines = [
        "# NFR-PERF-2 viewer benchmark (generated by `robocoord.viz.bench`)",
        "",
        "Each step = one simulation step + one full render (headless, off-screen "
        f"{SIZE[0]} × {SIZE[1]}). Criterion: episode-mean rate ≥ {TARGET:g} steps/s.",
        "",
        f"- runs: {len(records)}; measured: {len(ok)} "
        f"(capped {sum(r['status'] == 'capped' for r in ok)}); "
        f"skipped: {sum(r['status'] == 'skipped' for r in records)}; "
        f"errors: {sum(r['status'] == 'error' for r in records)}",
        f"- meeting the criterion: {len(ok) - len(below)} of {len(ok)} measured runs; "
        f"**below {TARGET:g} steps/s: {len(below)}**",
        "",
        "| demo | configuration | status | steps | rate (steps/s) | median ms | p95 ms | "
        "max ms | steps > 100 ms | ≥ 10 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in records:
        case = _case(r)
        if r["status"] in ("skipped", "error"):
            lines.append(f"| {r['demo']} | {case.label()} | {r['status']}: {r.get('reason')} "
                         "| | | | | | | |")  # fmt: skip
            continue
        lines.append(
            f"| {r['demo']} | {case.label()} | {r['status']} | {r['steps']} | {r['rate']:.1f} "
            f"| {r['median_ms']:.1f} | {r['p95_ms']:.1f} | {r['max_ms']:.1f} "
            f"| {r['over_100ms']} | {'yes' if r['meets_target'] else '**no**'} |"
        )
    if below:
        lines += ["", f"## Runs below {TARGET:g} steps/s (reported, not tuned)", ""]
        lines += [f"- {r['demo']} / {_case(r).label()}: {r['rate']:.1f} steps/s" for r in below]
    return "\n".join(lines) + "\n"


def _case(r: dict[str, Any]) -> Case:
    return Case(r["controller"], r["planner"], r["allocator"], r["supervisor"], r["shield"])


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m robocoord.viz.bench", description=__doc__)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--demo-set", type=Path, default=DEMO_SET)
    ap.add_argument("--demos", nargs="+", default=None, help="subset of demo names")
    ap.add_argument("--matrix", choices=["full", "required"], default="full")
    ap.add_argument("--max-steps", type=int, default=None, help="tests only: cut each episode")
    ap.add_argument("--cap-s", type=float, default=900.0, help="per-run wall-clock cap")
    a = ap.parse_args(argv)
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    entries = load_demo_set(a.demo_set)
    if a.demos:
        unknown = set(a.demos) - {e.name for e in entries}
        if unknown:
            raise SystemExit(f"unknown demo names: {sorted(unknown)}")
        entries = [e for e in entries if e.name in a.demos]
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "env.json").write_text(json.dumps(environment(), indent=1), "utf-8")
    path = a.out / "records.jsonl"
    done = set()
    if path.is_file():  # resumable: completed keys are not run again
        done = {json.loads(x)["key"] for x in path.read_text("utf-8").splitlines() if x.strip()}
    with path.open("a", encoding="utf-8") as fh:
        for entry in entries:
            for case in matrix(a.matrix):
                k = key(entry, case, a.max_steps)
                if k in done:
                    continue
                rec = {"key": k, **run_case(entry, case, max_steps=a.max_steps, cap_s=a.cap_s)}
                fh.write(json.dumps(rec) + "\n")
                fh.flush()
                rate = rec.get("rate")
                print(f"{entry.name:18s} {case.label():44s} {rec['status']:8s} "
                      f"{'' if rate is None else f'{rate:7.1f} steps/s'}", flush=True)  # fmt: skip
    records = [json.loads(x) for x in path.read_text("utf-8").splitlines() if x.strip()]
    (a.out / "summary.md").write_text(summary(records), "utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
