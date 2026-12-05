"""Dashboard state: everything the browser shows, derived from the real engine.

**One source for live and replay.** The engine writes one *step record* per step through a
:class:`robocoord.sim.trace.TraceWriter` (the trace format of ADR-7, unchanged). Live sessions
capture those records as they are written (:class:`CaptureWriter`); replays read them from a trace
file. :class:`Timeline` turns the same records into the event log, the per-step series, the robot
trails and the per-robot counters, so a replayed episode shows exactly what the live one showed.
Frames (positions, tasks, paths, map) come from :mod:`robocoord.viz.frames`: ``LiveSession`` builds
the system with the evaluation's composition, ``ReplaySession`` rebuilds frames from a trace.

**Sources of every number.** Counters marked ``records`` are counted from the step records
(live and replay). Live sessions add the engine's own :meth:`Engine.summary` (``engine``); replays
of a finished episode add the trace's summary record (``trace summary``). Wall-clock rates exist
only live and measure the dashboard session (engine step plus frame building).
"""

from __future__ import annotations

import importlib.util
import json
import threading
import time
import traceback
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from robocoord.sim.trace import TraceWriter
from robocoord.viz.frames import (
    ALLOCATORS,
    CONTROLLERS,
    PLANNERS,
    Frame,
    LiveSession,
    ReplaySession,
    ViewConfig,
    load_demo_set,
    missing_checkpoint,
    missing_local_data,
    scenario_spec,
)

MODE = {"I": "idle", "P": "to_pickup", "D": "to_dropoff"}
TRIGGERS = {
    "T1": "new goal (allocation)",
    "T2": "path blocked ahead (environment)",
    "T3": "off the reference path (controller)",
    "T4": "stall in front of an occupied cell",
    "T5": "retry after a failed call",
    "T6": "retry of a degraded plan",
    "T7": "deadlock detour",
    "T8": "endpoint recovery",
}
CONFLICTS = {
    "RRv": "robot–robot vertex",
    "RRs": "robot–robot swap",
    "ROv": "robot–obstacle vertex",
    "ROs": "robot–obstacle swap",
    "INV": "invalid move",
}
CONFLICT_KINDS = tuple(CONFLICTS)
TRAIL = 24  # positions kept per robot for the "actual movement" trail
EVENT_WINDOW = 400  # events sent at most per state request
LEVEL_INFO = {
    "static": "Evaluation level: static map, no moving obstacles or events",
    "obstacles": "Evaluation level: moving obstacles",
    "full": "Evaluation level: moving obstacles, map events and task arrivals",
}
OUT = Path("results/dashboard")  # git-ignored (results/)


# ------------------------------------------------------------------ record capture
class CaptureWriter(TraceWriter):
    """A trace writer that keeps every record in memory and, optionally, also writes the trace
    file (the unchanged JSONL format, so a recorded live run can be replayed later)."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.records: list[dict[str, Any]] = []
        self.path = Path(path) if path is not None else None
        self._file = TraceWriter(path) if path is not None else None

    def write(self, record: dict[str, Any]) -> None:
        self.records.append(record)
        if self._file is not None:
            self._file.write(record)

    def close(self) -> None:
        if self._file is not None:
            self._file.close()


# ------------------------------------------------------------------ timeline
@dataclass
class Timeline:
    """Event log, series, trails and per-robot counters derived from step records.

    Index 0 is the initial state (the header); index ``k`` is the state after the ``k``-th step.
    """

    robots: int
    scheduled_tasks: int
    max_steps: int
    positions: list[list[tuple[int, int]]] = field(default_factory=list)
    series: list[dict[str, Any]] = field(default_factory=list)
    flags: list[dict[str, Any]] = field(default_factory=list)
    robot_counts: list[list[list[int]]] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)
    summary: dict[str, Any] | None = None  # the trace's summary record, when present
    _tasks: dict[int, int] = field(default_factory=dict)  # task id -> priority

    #: per-robot counters, in this order
    COUNTERS = (
        "moves",
        "waits",
        "planner_calls",
        "deliveries",
        "supervisor",
        "shield",
        "conflicts",
    )

    @classmethod
    def from_header(cls, head: dict[str, Any]) -> Timeline:
        tl = cls(len(head["robots"]), len(head["tasks"]), int(head["max_steps"]))
        tl._tasks = {int(t[0]): int(t[5]) for t in head["tasks"]}
        tl.positions.append([(int(p[0]), int(p[1])) for p in head["robots"]])
        zero = {k: 0 for k in CONFLICT_KINDS}
        tl.series.append(
            {
                "t": 0,
                "released": 0,
                "delivered": 0,
                "picked": 0,
                "tasks_known": len(head["tasks"]),
                "open": 0,
                "conflicts": 0,
                "conflicts_cum": 0,
                "by_kind": dict(zero),
                "by_kind_cum": dict(zero),
                "idle": tl.robots,
                "to_pickup": 0,
                "to_dropoff": 0,
                "waiting": 0,
                "moved": 0,
                "planner_calls": 0,
                "planner_calls_cum": 0,
                "replans": 0,
                "replans_cum": 0,
                "by_trigger_cum": {},
                "supervisor": 0,
                "supervisor_cum": 0,
                "shield": 0,
                "shield_cum": 0,
                "map_events": 0,
                "map_events_cum": 0,
                "deadlock": 0,
                "deadlock_cum": 0,
                "endpoint": 0,
                "endpoint_cum": 0,
                "wall_ms": None,
            }
        )
        tl.flags.append(_empty_flags())
        tl.robot_counts.append([[0] * len(cls.COUNTERS) for _ in range(tl.robots)])
        tl._log(
            0,
            "info",
            f"Episode start: {tl.robots} robots, {tl.scheduled_tasks} scheduled "
            f"tasks, horizon {tl.max_steps} steps",
        )
        return tl

    # -------------------------------------------------------------- events
    def _log(
        self,
        t: int,
        kind: str,
        text: str,
        robots: Sequence[int] = (),
        cells: Sequence[Sequence[int]] = (),
    ) -> None:
        self.events.append(
            {
                "seq": len(self.events) + 1,
                "t": t,
                "kind": kind,
                "text": text,
                "robots": list(robots),
                "cells": [list(c) for c in cells],
            }
        )

    # -------------------------------------------------------------- one step
    def add(self, rec: dict[str, Any], wall_ms: float | None = None) -> None:
        t = int(rec["t"])
        prev = self.series[-1]
        before = self.positions[-1]
        robots = rec["robots"]
        pos = [(int(r[0]), int(r[1])) for r in robots]
        modes = [MODE[r[2]] for r in robots]
        counts = [list(c) for c in self.robot_counts[-1]]
        flags = _empty_flags()

        for j, px, py, dx, dy, pr, _rel in rec.get("new_tasks", []):
            self._tasks[int(j)] = int(pr)
            self._log(
                t,
                "task",
                f"New task {j} arrived: pickup ({px}, {py}) → drop-off ({dx}, {dy}), priority {pr}",
                cells=[(px, py)],
            )
        for j in rec.get("released", []):
            self._log(t, "task", f"Task {j} released (priority {self._tasks.get(int(j), '?')})")
        for rid, j in rec.get("assigned", []):
            self._log(t, "task", f"Robot {rid} assigned task {j}", robots=[rid])
        for rid in rec.get("unassigned", []):
            self._log(t, "task", f"Robot {rid} released its task (re-auction)", robots=[rid])
        for rid, j in rec.get("picked", []):
            self._log(t, "task", f"Robot {rid} picked up task {j}", robots=[rid])
        for rid, j in rec.get("delivered", []):
            counts[rid][3] += 1
            self._log(t, "deliver", f"Robot {rid} delivered task {j}", robots=[rid])
        for x, y, kind in rec.get("map_events", []):
            flags["map"].append([x, y, kind])
            self._log(
                t,
                "map",
                f"Map event: cell ({x}, {y}) {'blocked' if kind == 'block' else 'reopened'}",
                cells=[(x, y)],
            )
        alloc = rec.get("alloc")
        if alloc and alloc.get("triggers"):
            self._log(t, "alloc", "Re-auction triggered by " + ", ".join(alloc["triggers"]))
        plans = rec.get("plans", [])
        by_trigger = dict(prev["by_trigger_cum"])
        replans = 0
        for rid, trig, status, degraded, length in plans:
            counts[rid][2] += 1
            by_trigger[trig] = by_trigger.get(trig, 0) + 1
            if trig != "T1":
                replans += 1
            if trig == "T3":
                flags["deviated"].append(rid)
            tail = f", path {length} cells" if status == "ok" else ""
            self._log(
                t,
                "plan",
                f"Robot {rid} planner call {trig} ({TRIGGERS.get(trig, trig)}): "
                f"{status}{' (degraded)' if degraded else ''}{tail}",
                robots=[rid],
            )
        by_kind = {k: 0 for k in CONFLICT_KINDS}
        for kind, ents, at_fault in rec.get("events", []):
            by_kind[kind] = by_kind.get(kind, 0) + 1
            flags["conflicts"].append({"kind": kind, "entities": list(ents)})
            involved = [int(e[1:]) for e in ents if e.startswith("r")]
            for rid in involved:
                counts[rid][6] += 1
            fault = f"; at fault: robot {', '.join(map(str, at_fault))}" if at_fault else ""
            self._log(
                t,
                "conflict",
                f"Proposed {CONFLICTS.get(kind, kind)} conflict "
                f"{' / '.join(ents)}: cancelled by the arbiter{fault}",
                robots=involved,
            )
        for rid, reason, pol, exe in rec.get("supervisor", []):
            counts[rid][4] += 1
            flags["supervisor"].append(rid)
            self._log(
                t,
                "supervisor",
                f"Supervisor changed robot {rid}: {pol} → {exe} ({reason})",
                robots=[rid],
            )
        for rid, act, cell, reason in rec.get("shield", []):
            counts[rid][5] += 1
            flags["shield"].append(rid)
            self._log(
                t,
                "shield",
                f"Shield stopped robot {rid}: move {act} into {tuple(cell)} "
                f"({reason} obstacle cell)",
                robots=[rid],
                cells=[cell],
            )
        for kind, members, _robot, cell in rec.get("deadlock", []):
            flags["deadlock"].extend(int(m) for m in members)
            where = f" via passing cell {tuple(cell)}" if cell else ""
            self._log(
                t,
                "deadlock",
                f"Deadlock resolver: {kind.replace('_', ' ')} "
                f"(robots {', '.join(map(str, members))}){where}",
                robots=members,
                cells=[cell] if cell else [],
            )
        for kind, robot, cell in rec.get("endpoint", []):
            flags["endpoint"].append(int(robot))
            where = f" at {tuple(cell)}" if cell else ""
            self._log(
                t,
                "endpoint",
                f"Endpoint recovery: {kind.replace('_', ' ')} for robot {robot}{where}",
                robots=[robot],
                cells=[cell] if cell else [],
            )

        waiting = moved = 0
        for i, (p0, p1) in enumerate(zip(before, pos, strict=True)):
            if p0 != p1:
                moved += 1
                counts[i][0] += 1
            elif modes[i] != "idle":
                waiting += 1
                counts[i][1] += 1
                flags["waiting"].append(i)
        released = prev["released"] + len(rec.get("released", []))
        delivered = prev["delivered"] + len(rec.get("delivered", []))
        nconf = sum(by_kind.values())
        row = {
            "t": t,
            "released": released,
            "delivered": delivered,
            "picked": prev["picked"] + len(rec.get("picked", [])),
            "tasks_known": prev["tasks_known"] + len(rec.get("new_tasks", [])),
            "open": released - delivered,
            "conflicts": nconf,
            "conflicts_cum": prev["conflicts_cum"] + nconf,
            "by_kind": by_kind,
            "by_kind_cum": {k: prev["by_kind_cum"][k] + by_kind.get(k, 0) for k in CONFLICT_KINDS},
            "idle": modes.count("idle"),
            "to_pickup": modes.count("to_pickup"),
            "to_dropoff": modes.count("to_dropoff"),
            "waiting": waiting,
            "moved": moved,
            "planner_calls": len(plans),
            "planner_calls_cum": prev["planner_calls_cum"] + len(plans),
            "replans": replans,
            "replans_cum": prev["replans_cum"] + replans,
            "by_trigger_cum": by_trigger,
            "supervisor": len(rec.get("supervisor", [])),
            "supervisor_cum": prev["supervisor_cum"] + len(rec.get("supervisor", [])),
            "shield": len(rec.get("shield", [])),
            "shield_cum": prev["shield_cum"] + len(rec.get("shield", [])),
            "map_events": len(rec.get("map_events", [])),
            "map_events_cum": prev["map_events_cum"] + len(rec.get("map_events", [])),
            "deadlock": len(rec.get("deadlock", [])),
            "deadlock_cum": prev["deadlock_cum"] + len(rec.get("deadlock", [])),
            "endpoint": len(rec.get("endpoint", [])),
            "endpoint_cum": prev["endpoint_cum"] + len(rec.get("endpoint", [])),
            "wall_ms": wall_ms,
        }
        self.series.append(row)
        self.positions.append(pos)
        self.flags.append(flags)
        self.robot_counts.append(counts)

    def finish(self, summary: dict[str, Any] | None, terminated: bool | None) -> None:
        self.summary = summary
        t = self.series[-1]["t"]
        if terminated:
            self._log(t, "done", "Episode terminated: every released task delivered")
        elif summary is not None or t >= self.max_steps:
            self._log(t, "done", f"Episode reached its horizon at t = {t}")

    # -------------------------------------------------------------- queries
    def trails(self, k: int) -> list[list[list[int]]]:
        lo = max(0, k - TRAIL)
        return [[list(self.positions[j][i]) for j in range(lo, k + 1)] for i in range(self.robots)]

    def robot_stats(self, k: int) -> list[dict[str, int]]:
        return [dict(zip(self.COUNTERS, c, strict=True)) for c in self.robot_counts[k]]


def _empty_flags() -> dict[str, Any]:
    return {
        "conflicts": [],
        "supervisor": [],
        "shield": [],
        "deviated": [],
        "deadlock": [],
        "endpoint": [],
        "map": [],
        "waiting": [],
    }


# ------------------------------------------------------------------ sessions
def _frame_json(frame: Frame) -> dict[str, Any]:
    tasks = {k.id: k for k in frame.tasks}

    def goal(mode: str, task: int | None) -> list[int] | None:
        if task is None or mode == "idle" or task not in tasks:
            return None
        k = tasks[task]
        return list(k.pickup if mode == "to_pickup" else k.dropoff)

    return {
        "t": frame.t,
        "max_steps": frame.max_steps,
        "done": frame.done,
        "width": frame.width,
        "height": frame.height,
        "robots": [
            {
                "id": r.id,
                "pos": list(r.pos),
                "mode": r.mode,
                "task": r.task,
                "goal": goal(r.mode, r.task),
                "path": [list(c) for c in r.path] if r.path else None,
            }
            for r in frame.robots
        ],
        "obstacles": [list(o) for o in frame.obstacles],
        "tasks": [
            {
                "id": k.id,
                "pickup": list(k.pickup),
                "dropoff": list(k.dropoff),
                "priority": k.priority,
                "release": k.release,
                "status": k.status,
                "robot": k.robot,
            }
            for k in frame.tasks
        ],
        "event_cells": [[c[0], c[1], blocked] for c, blocked in frame.event_cells],
        "paths_available": frame.paths_available,
        "num_priorities": frame.num_priorities,
    }


def torch_available() -> bool:
    return importlib.util.find_spec("torch") is not None


class Dashboard:
    """One dashboard: a live session or a replay, stepped by a background thread."""

    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.mode: str | None = None  # "live" | "replay" | None
        self.cfg: ViewConfig | None = None
        self.config_extra: dict[str, Any] = {}
        self.live: LiveSession | None = None
        self.capture: CaptureWriter | None = None
        self.replay: ReplaySession | None = None
        self.replay_path: str | None = None
        self.timeline: Timeline | None = None
        self.cursor = 0
        self.running = False
        self.speed = 10.0  # steps per second; 0 = as fast as possible
        self.error: str | None = None
        self.epoch = 0  # changes whenever the log and series must be re-sent from scratch
        self.runs: list[dict[str, Any]] = []
        self.run_started: float | None = None
        self.steps_since_play = 0
        self._recorded = False
        self._options: dict[str, Any] | None = None
        self._thread = threading.Thread(target=self._loop, daemon=True, name="dashboard-sim")
        self._thread.start()

    # -------------------------------------------------------------- loading
    def load_live(self, body: dict[str, Any]) -> None:
        cfg = ViewConfig(
            scenario=str(body.get("scenario", "level:full")),
            seed=int(body.get("seed", 10_020)),
            planner=_choice(body.get("planner", "astar"), PLANNERS, "planner"),
            allocator=_choice(body.get("allocator", "auction"), ALLOCATORS, "allocator"),
            controller=_choice(body.get("controller", "baseline"), CONTROLLERS, "controller"),
            policy_seed=int(body.get("policy_seed", 1)),
            supervisor=bool(body.get("supervisor", False)),
            shield=bool(body.get("shield", False)),
        )
        if cfg.policy_seed not in (1, 2, 3):
            raise ValueError("policy seed must be 1, 2 or 3")
        if cfg.learned and not torch_available():
            raise RuntimeError("learned controllers need PyTorch (the 'marl' extra)")
        record = bool(body.get("record", False))
        path = None
        if record:
            stamp = time.strftime("%Y%m%d-%H%M%S")
            path = OUT / "traces" / f"{stamp}_{cfg.controller}_{cfg.planner}_s{cfg.seed}.jsonl"
        capture = CaptureWriter(path)
        try:
            session = LiveSession(cfg, trace=capture)  # the evaluation's composition (frames.py)
        except BaseException:
            capture.close()
            if path is not None and path.exists() and path.stat().st_size == 0:
                path.unlink()
            raise
        with self.lock:
            self._close()
            self.mode, self.cfg, self.live, self.capture = "live", cfg, session, capture
            self.replay = None
            self.timeline = Timeline.from_header(capture.records[0])
            self.cursor = 0
            self.error = None
            self.running = False
            self._recorded = False
            self.epoch += 1
            self.config_extra = {"record": str(path) if path else None}

    def load_replay(self, path_text: str) -> None:
        path = Path(path_text).expanduser()
        if path.suffix != ".jsonl" or not path.is_file():
            raise FileNotFoundError(f"{path}: not a .jsonl trace file")
        lines = [json.loads(x) for x in path.read_text("utf-8").splitlines() if x.strip()]
        if not lines or lines[0].get("type") != "header":
            raise ValueError(f"{path}: not a robocoord trace (no header record)")
        replay = ReplaySession(path)
        tl = Timeline.from_header(lines[0])
        summary = None
        for rec in lines[1:]:
            if rec.get("type") == "step":
                tl.add(rec)
            elif rec.get("type") == "summary":
                summary = rec.get("metrics")
        tl.finish(summary, None if summary is None else _terminated(summary, tl))
        with self.lock:
            self._close()
            self.mode, self.replay, self.replay_path = "replay", replay, str(path)
            self.live = self.capture = None
            self.cfg = None
            self.timeline = tl
            self.cursor = 0
            self.error = None
            self.running = False
            self.epoch += 1
            self.config_extra = {
                "header": {
                    k: v
                    for k, v in lines[0].items()
                    if k in ("scenario", "seed", "coordinator", "shield", "max_steps")
                }
            }

    def _close(self) -> None:
        if self.live is not None:
            self.live.close()

    # -------------------------------------------------------------- stepping
    def _step_live(self) -> None:
        assert self.live is not None and self.timeline is not None and self.capture is not None
        if self.live.engine.done:
            self.running = False
            return
        t0 = time.perf_counter()
        try:
            self.live.step()
        except Exception as exc:  # engine errors are shown, never swallowed silently
            self.running = False
            self.error = f"Simulation error at t={self.live.engine.t}: {type(exc).__name__}: {exc}"
            traceback.print_exc()
            return
        wall = (time.perf_counter() - t0) * 1000.0
        rec = next(r for r in reversed(self.capture.records) if r.get("type") == "step")
        self.timeline.add(rec, wall_ms=wall)
        self.cursor = len(self.timeline.series) - 1
        self.steps_since_play += 1
        engine = self.live.engine
        if engine.terminated or engine.truncated:  # the step just taken may have ended it
            self.running = False
            summary = self.live.engine.summary().to_dict()
            self.timeline.finish(summary, self.live.engine.terminated)
            self._record_run(summary)

    def _record_run(self, m: dict[str, Any]) -> None:
        if self._recorded or self.cfg is None or self.timeline is None:
            return
        self._recorded = True
        c, s = self.cfg, self.timeline.series[-1]
        walls = [r["wall_ms"] for r in self.timeline.series if r["wall_ms"] is not None]
        self.runs.append(
            {
                "id": len(self.runs) + 1,
                "scenario": c.scenario,
                "seed": c.seed,
                "planner": c.planner,
                "allocator": c.allocator,
                "controller": c.controller,
                "policy_seed": c.policy_seed if c.learned else None,
                "rsd": c.supervisor,
                "shield": c.shield,
                "steps": m["steps"],
                "terminated": bool(self.live and self.live.engine.terminated),
                "released": m["tasks_released"],
                "delivered": m["tasks_delivered"],
                "completion": m["completion_rate"],
                "makespan": m["makespan"],
                "mean_flow_time": m["mean_flow_time"],
                "conflicts_total": m["conflicts_total"],
                "conflicts_per_100": m["conflicts_per_100_robot_steps"],
                "physical_collisions": m["physical_collisions"],
                "planner_calls": (m["extra"].get("planning") or {}).get("calls"),
                "replans": s["replans_cum"],
                "supervisor_changes": s["supervisor_cum"],
                "shield_interventions": s["shield_cum"],
                "utilisation": m["utilisation"],
                "mean_step_ms": round(sum(walls) / len(walls), 3) if walls else None,
                "trace": self.config_extra.get("record"),
            }
        )

    def _loop(self) -> None:
        while True:
            delay = 0.03
            with self.lock:
                if self.running and self.timeline is not None:
                    if self.mode == "live":
                        self._step_live()
                    elif self.mode == "replay":
                        if self.cursor < len(self.timeline.series) - 1:
                            self.cursor += 1
                            self.steps_since_play += 1
                        else:
                            self.running = False
                    delay = 1.0 / self.speed if self.speed > 0 else 0.0
            time.sleep(delay)  # outside the lock: the HTTP thread always gets a turn

    # -------------------------------------------------------------- controls
    def control(self, action: str, value: float | None = None) -> None:
        with self.lock:
            if action == "speed":
                if value is None or value < 0:
                    raise ValueError("speed must be >= 0 (0 = as fast as possible)")
                self.speed = float(value)
                return
            if self.timeline is None:
                raise RuntimeError("load a configuration or a trace first")
            if action == "play":
                done = (
                    self.live.engine.done
                    if self.mode == "live" and self.live
                    else self.cursor >= len(self.timeline.series) - 1
                )
                self.running = not done
                self.run_started, self.steps_since_play = time.perf_counter(), 0
            elif action == "pause":
                self.running = False
            elif action == "step":
                self.running = False
                if self.mode == "live":
                    self._step_live()
                else:
                    self.cursor = min(self.cursor + 1, len(self.timeline.series) - 1)
            elif action == "back":
                if self.mode != "replay":
                    raise ValueError("stepping back is available in replay only")
                self.running = False
                self.cursor = max(0, self.cursor - 1)
                self.epoch += 1
            elif action == "seek":
                if self.mode != "replay" or value is None:
                    raise ValueError("seeking is available in replay only")
                self.running = False
                self.cursor = max(0, min(int(value), len(self.timeline.series) - 1))
                self.epoch += 1
            elif action == "reset":
                self.running = False
                if self.mode == "live" and self.cfg is not None:
                    body = {**vars(self.cfg), "record": bool(self.config_extra.get("record"))}
                    self.load_live(body)  # rebuild from t = 0 with the same seed
                else:
                    self.cursor = 0
                    self.epoch += 1
            else:
                raise ValueError(f"unknown action {action!r}")

    # -------------------------------------------------------------- state
    def state(self, epoch: int, since_event: int, since_series: int, mapkey: str) -> dict[str, Any]:
        with self.lock:
            base: dict[str, Any] = {
                "mode": self.mode,
                "running": self.running,
                "speed": self.speed,
                "error": self.error,
                "epoch": self.epoch,
                "runs": len(self.runs),
            }
            tl = self.timeline
            if tl is None:
                return base
            k = self.cursor
            frame = self._frame(k)
            fj = _frame_json(frame)
            key = str(hash("".join(frame.rows)))
            if key != mapkey:
                fj["rows"] = frame.rows
            fj["mapkey"] = key
            reset = epoch != self.epoch
            t_now = tl.series[k]["t"]
            if reset:
                events = [e for e in tl.events if e["t"] <= t_now][-EVENT_WINDOW:]
                series = tl.series[: k + 1]
            else:
                events = [e for e in tl.events if e["seq"] > since_event and e["t"] <= t_now]
                events = events[-EVENT_WINDOW:]
                series = tl.series[since_series : k + 1]
            return {
                **base,
                "reset": reset,
                "status": self._status(frame),
                "config": self._config(),
                "cursor": k,
                "last_index": len(tl.series) - 1,
                "frame": fj,
                "flags": tl.flags[k],
                "trails": tl.trails(k),
                "robot_stats": tl.robot_stats(k),
                "events": events,
                "series": series,
                "series_from": 0 if reset else since_series,
                "metrics": self._metrics(k),
            }

    def _frame(self, k: int) -> Frame:
        if self.mode == "live":
            assert self.live is not None
            return self.live.frame
        assert self.replay is not None
        return self.replay.frames[k]

    def _status(self, frame: Frame) -> str:
        if self.error:
            return "error"
        if self.mode == "live":
            assert self.live is not None
            e = self.live.engine
            if e.terminated:
                return "completed"
            if e.truncated:
                return "horizon"
            return "running" if self.running else ("paused" if e.t > 0 else "ready")
        assert self.timeline is not None
        last = self.cursor >= len(self.timeline.series) - 1
        if self.running:
            return "replaying"
        return "replay-end" if last else "replay-paused"

    def _config(self) -> dict[str, Any]:
        if self.mode == "live" and self.cfg is not None:
            c = self.cfg
            spec = self.live.spec if self.live else None
            return {
                "source": "live engine",
                "scenario": c.scenario,
                "seed": c.seed,
                "planner": c.planner,
                "allocator": c.allocator,
                "controller": c.controller,
                "policy_seed": c.policy_seed if c.learned else None,
                "rsd": c.supervisor,
                "shield": c.shield,
                "deadlock_resolver": c.controller == "baseline" or c.supervisor,
                "endpoint_recovery": True,
                "record": self.config_extra.get("record"),
                "scenario_info": _spec_info(spec) if spec is not None else None,
            }
        head = self.config_extra.get("header", {})
        return {
            "source": "trace replay",
            "trace": self.replay_path,
            **head,
            "note": "A trace header records the scenario, seed, coordinator and shield; "
            "the controller and supervisor are not stored in traces.",
        }

    def _metrics(self, k: int) -> dict[str, Any]:
        tl = self.timeline
        assert tl is not None
        s = tl.series[k]
        out: dict[str, Any] = {
            "records": s,
            "robots": tl.robots,
            "scheduled_tasks": tl.scheduled_tasks,
        }
        walls = [r["wall_ms"] for r in tl.series[max(1, k - 19) : k + 1] if r["wall_ms"]]
        out["rate"] = {
            "compute_steps_per_s": round(1000.0 / (sum(walls) / len(walls)), 1) if walls else None,
            "mean_step_ms": round(sum(walls) / len(walls), 3) if walls else None,
            "achieved_steps_per_s": (
                round(self.steps_since_play / (time.perf_counter() - self.run_started), 1)
                if self.running and self.run_started and self.steps_since_play > 1
                else None
            ),
        }
        if self.mode == "live" and self.live is not None:
            m = self.live.engine.summary().to_dict()
            out["engine"] = {
                key: m[key]
                for key in (
                    "steps",
                    "tasks_released",
                    "tasks_delivered",
                    "completion_rate",
                    "makespan",
                    "mean_flow_time",
                    "utilisation",
                    "wait_ratio",
                    "path_efficiency",
                    "conflicts_total",
                    "conflicts",
                    "conflicts_prevented",
                    "physical_collisions",
                    "conflicts_per_100_robot_steps",
                    "blocked_moves",
                    "throughput_per_100_steps",
                )
            }
            extra = m.get("extra", {})
            planning = extra.get("planning") or {}
            out["engine"]["planner_calls"] = planning.get("calls")
            out["engine"]["calls_by_trigger"] = planning.get("calls_by_trigger")
            out["engine"]["supervisor"] = extra.get("supervisor")
            out["engine"]["shield"] = extra.get("shield")
        else:
            out["trace_complete"] = tl.summary is not None  # a summary record ends the trace
            if tl.summary is not None and k == len(tl.series) - 1:
                out["trace_summary"] = tl.summary
        return out

    # -------------------------------------------------------------- catalogue
    def options(self) -> dict[str, Any]:
        if self._options is None:
            self._options = build_options()
        opts = dict(self._options)
        opts["traces"] = list_traces()
        return opts

    def export_runs(self) -> str:
        with self.lock:
            OUT.mkdir(parents=True, exist_ok=True)
            path = OUT / f"runs_{time.strftime('%Y%m%d-%H%M%S')}.json"
            path.write_text(json.dumps(self.runs, indent=1), "utf-8")
            return str(path)


def _terminated(summary: dict[str, Any], tl: Timeline) -> bool:
    """A finished episode that stopped before its horizon terminated (every task delivered);
    one that ran to the horizon was truncated (the engine's two end conditions)."""
    return int(summary.get("steps", tl.series[-1]["t"])) < tl.max_steps


def _choice(value: Any, allowed: Sequence[str], name: str) -> str:
    if value not in allowed:
        raise ValueError(f"unknown {name} {value!r}; expected one of {list(allowed)}")
    return str(value)


def _spec_info(spec: Any) -> dict[str, Any]:
    g = spec.grid
    return {
        "name": spec.name,
        "width": g.width,
        "height": g.height,
        "free_cells": g.num_free(),
        "robots": len(spec.robots),
        "scheduled_tasks": len(spec.tasks),
        "dynamic_obstacles": len(spec.obstacles),
        "obstacle_models": sorted({o.model for o in spec.obstacles}),
        "arrivals": spec.arrivals.kind,
        "map_events": len(spec.map_events),
        "max_steps": spec.max_steps,
        "priorities": spec.num_priorities,
    }


def build_options() -> dict[str, Any]:
    """What can be run here, with the reason when something cannot (checked, not assumed)."""
    scenarios: list[dict[str, Any]] = []
    for level, text in LEVEL_INFO.items():
        scenarios.append(
            {
                "value": f"level:{level}",
                "label": f"Level: {level}",
                "group": "Evaluation levels (generated per seed)",
                "note": text,
            }
        )
    demo_names = {}
    for d in load_demo_set():
        why = missing_local_data(d)
        demo_names[d.scenario] = d.name
        if d.scenario.startswith("level:"):
            continue
        scenarios.append(
            {
                "value": d.scenario,
                "label": f"Demo: {d.name}",
                "group": "Demo set",
                "note": d.case,
                "seed": d.seed,
                "available": why is None,
                "reason": why,
            }
        )
    for p in sorted(Path("configs/scenarios").glob("*.toml")):
        value = p.as_posix()
        if value in demo_names:
            continue
        scenarios.append(
            {
                "value": value,
                "label": p.stem.replace("_", " "),
                "group": "Scenario files",
                "note": value,
            }
        )
    for s in scenarios:
        if s.get("available") is False:
            continue  # the reason is already recorded (e.g. missing local Kaggle data)
        try:
            spec = scenario_spec(ViewConfig(s["value"], 10_020))
            s["available"], s["info"] = True, _spec_info(spec)
        except Exception as exc:  # a scenario that cannot be built is listed with its reason
            s["available"], s["reason"] = False, f"{type(exc).__name__}: {exc}"
    has_torch = torch_available()
    policies: dict[str, dict[str, Any]] = {}
    for ctrl in ("madql", "mappo", "ippo"):
        policies[ctrl] = {}
        for seed in (1, 2, 3):
            why = (
                "PyTorch (the 'marl' extra) is not installed"
                if not has_torch
                else (missing_checkpoint(ctrl, seed))
            )
            policies[ctrl][str(seed)] = {"available": why is None, "reason": why}
    from robocoord.experiments.final_eval import TEST_BLOCKS

    return {
        "scenarios": scenarios,
        "planners": {"astar": "A*", "rrtstar": "RRT* (evaluation budget)"},
        "allocators": {"auction": "Auction (ε-scaling)", "sequential": "Sequential auction"},
        "controllers": {
            "baseline": "Right-of-way baseline",
            "reference": "Reference follower",
            "madql": "MADQL",
            "mappo": "MAPPO",
            "ippo": "IPPO",
        },
        "policies": policies,
        "torch": has_torch,
        "test_blocks": {k: [v.start, v.stop - 1] for k, v in TEST_BLOCKS.items()},
        "rules": {
            "rsd": "R+S+D (Execution Supervisor R+S with frozen parameters + deadlock resolver) "
            "applies to learned controllers only.",
            "resolver": "The deadlock resolver is on for the baseline and with R+S+D (the "
            "evaluation's rule); endpoint recovery is always on.",
            "change": "Changing any setting rebuilds the episode from t = 0 with the same seed; "
            "nothing is switched mid-episode.",
        },
    }


def list_traces() -> list[dict[str, Any]]:
    out = []
    for root in (OUT / "traces", Path("results/scratch")):
        if root.is_dir():
            for p in sorted(root.glob("*.jsonl"), key=lambda q: q.stat().st_mtime, reverse=True):
                out.append(
                    {
                        "path": p.as_posix(),
                        "size": p.stat().st_size,
                        "modified": time.strftime(
                            "%Y-%m-%d %H:%M", time.localtime(p.stat().st_mtime)
                        ),
                    }
                )
    return out[:50]


def historical_results() -> dict[str, Any]:
    """The tracked E5/E6 analyses (test seeds, protocol Revision 4, analysis v2), unchanged.
    Historical evidence: never mixed with live measurements."""
    out: dict[str, Any] = {"available": False}
    e5p = Path("results/final/e5/analysis/analysis.json")
    e6p = Path("results/final/e6/analysis/analysis.json")
    if e5p.is_file():
        a = json.loads(e5p.read_text("utf-8"))
        out["e5"] = {
            "source": e5p.as_posix(),
            "records": a["integrity"]["records"],
            "physical_collisions": a["integrity"]["physical_collisions"],
            "rows": [
                {
                    k: r[k]
                    for k in (
                        "arm",
                        "family",
                        "planner",
                        "allocator",
                        "level",
                        "episodes",
                        "completion",
                        "conflicts_per_100",
                        "rr_per_episode",
                        "ro_per_episode",
                        "flow_time_delivered_only",
                        "truncated",
                    )
                }
                for r in a["descriptive"]
            ],
        }
        out["available"] = True
    if e6p.is_file():
        b = json.loads(e6p.read_text("utf-8"))
        out["e6"] = {
            "source": e6p.as_posix(),
            "records": b["integrity"]["records"],
            "outcomes": [
                {
                    k: r[k]
                    for k in (
                        "cell",
                        "controller",
                        "planner",
                        "episodes",
                        "completion",
                        "completion_low",
                        "completion_high",
                        "conflicts_per_episode",
                        "wall_ms_per_step",
                        "timeout",
                        "error",
                    )
                }
                for r in b["outcomes"]
            ],
            "scaling": [
                {
                    k: r[k]
                    for k in (
                        "controller",
                        "planner",
                        "N",
                        "wall_ms_per_step",
                        "exponent",
                        "low",
                        "high",
                    )
                }
                for r in b["scaling"]
            ],
            "not_measured": b.get("not_measured", []),
        }
        out["available"] = True
    return out
