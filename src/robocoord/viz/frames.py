"""Viewer data model, live sessions and trace replay (pygame-free).

**Live** (:class:`LiveSession`) builds the system exactly as the evaluation does: the coordinator
and controller come from :func:`robocoord.marl.evaluation._system` (read-only reuse of the frozen
composition: auction or sequential allocator, endpoint recovery on, deadlock resolver on for the
baseline or with R + S + D), the supervisor ``R+S`` with the frozen Stage 3a parameters, and the
optional predictive shield. Every frame is read from the engine; nothing is simulated here.

**Replay** (:class:`ReplaySession`) reconstructs frames from a trace JSONL written by
:class:`robocoord.sim.trace.TraceWriter` (header + step records). Reference paths are not part of
traces, so a replayed frame has none (``paths_available = False``).

**Overlays** are derived from the same data in both modes, so a replayed frame equals the live one:
deviations are the robots with a T3 planner call in the step (model §9.3: off the reference path
after their own action; live from the coordinator's ``trace_fields()``, replay from the step
record's ``plans``); shield interventions name the stopped robots (``StepOutcome.shield_events`` /
the record's ``shield``); map-event cells are the cells whose state differs from the initial map.

**Test seeds:** every viewer scenario refuses the held-out E5/E6/E7 test seeds, with the same rule
as the data-scenario loader (``final_eval.TEST_BLOCKS``).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from robocoord.marl import evaluation
from robocoord.marl.evaluation import EvalTask
from robocoord.marl.scenarios import LEVELS
from robocoord.scenario.loader import load_scenario
from robocoord.scenario.spec import ScenarioError, ScenarioSpec
from robocoord.sim.engine import Engine
from robocoord.sim.trace import TraceWriter

CONTROLLERS = ("baseline", "reference", "madql", "mappo", "ippo")
PLANNERS = ("astar", "rrtstar")
ALLOCATORS = ("auction", "sequential")
MODE = {"I": "idle", "P": "to_pickup", "D": "to_dropoff"}


@dataclass
class RobotState:
    id: int
    pos: tuple[int, int]
    mode: str
    task: int | None
    goal: tuple[int, int] | None = None
    path: list[tuple[int, int]] | None = None


@dataclass
class TaskState:
    id: int
    pickup: tuple[int, int]
    dropoff: tuple[int, int]
    priority: int
    release: int
    status: str  # unreleased | pending | assigned | picked | delivered
    robot: int | None = None


@dataclass
class Frame:
    """One snapshot after ``t`` steps. ``rows`` lists the map top row first (``to_rows``)."""

    t: int
    max_steps: int
    rows: list[str]
    robots: list[RobotState]
    obstacles: list[tuple[int, int]]
    tasks: list[TaskState]
    conflicts: list[tuple[str, tuple[str, ...]]] = field(default_factory=list)
    supervisor: list[int] = field(default_factory=list)  # robots changed this step
    shield: int = 0
    done: bool = False
    hud: dict[str, Any] = field(default_factory=dict)
    paths_available: bool = True
    deviated: list[int] = field(default_factory=list)  # robots with a T3 call this step
    shielded: list[int] = field(default_factory=list)  # robots whose move the shield stopped
    # cells whose state differs from the initial map: ((x, y), blocked now)
    event_cells: list[tuple[tuple[int, int], bool]] = field(default_factory=list)
    num_priorities: int = 3

    @property
    def width(self) -> int:
        return len(self.rows[0]) if self.rows else 0

    @property
    def height(self) -> int:
        return len(self.rows)


def changed_cells(
    initial: Sequence[str], rows: Sequence[str]
) -> list[tuple[tuple[int, int], bool]]:
    """Cells whose state differs from the initial map (``rows`` top row first, y upwards)."""
    h = len(rows)
    return [
        ((x, h - 1 - ri), ch == "@")
        for ri, (a, b) in enumerate(zip(initial, rows, strict=True))
        if a != b
        for x, ch in enumerate(b)
        if ch != a[x]
    ]


def deviated_robots(plans: Sequence[Sequence[Any]]) -> list[int]:
    """Robots with a T3 planner call (off the reference path after their own action)."""
    return sorted({int(p[0]) for p in plans if p[1] == "T3"})


# ------------------------------------------------------------------ configuration
@dataclass(frozen=True)
class ViewConfig:
    scenario: str = "level:full"  # "level:<static|obstacles|full>" or a scenario TOML path
    seed: int = 10_020
    planner: str = "astar"
    allocator: str = "auction"
    controller: str = "baseline"
    policy_seed: int = 1
    supervisor: bool = False  # R + S + D (learned controllers only)
    shield: bool = False

    def describe(self) -> str:
        ctrl = self.controller + (f" s{self.policy_seed}" if self.learned else "")
        layers = (" +R+S+D" if self.supervisor else "") + (" +shield" if self.shield else "")
        return f"{self.scenario} #{self.seed} | {self.planner} | {self.allocator} | {ctrl}{layers}"

    @property
    def learned(self) -> bool:
        return self.controller in ("madql", "mappo", "ippo")


MODELS = Path("models/manifest.json")


def committed_model(controller: str, seed: int, root: Path = Path()) -> str | None:
    """The committed copy (``models/``, ADR-9) of a family's median policy, or ``None`` when the
    manifest lists no model for this controller and training seed (or the file is absent)."""
    manifest = root / MODELS
    if not manifest.is_file():
        return None
    for m in json.loads(manifest.read_text("utf-8"))["models"]:
        if m["family"] == controller and int(m["training_seed"]) == seed:
            return str(m["file"]) if (root / m["file"]).is_file() else None
    return None


def checkpoint_for(controller: str, seed: int, root: Path = Path()) -> str:
    """Forward-configuration policies: historical MADQL, SCB-C v5 MAPPO / IPPO picks.

    The median policies (MADQL seed 2, MAPPO seed 3, IPPO seed 3) come from the committed byte-exact
    copies in ``models/``; every other seed only from the local training results
    (``final_tasks.policies``, unchanged). A missing checkpoint raises; no other model is used in
    its place."""
    committed = committed_model(controller, seed, root)
    if committed is not None:
        return committed
    from robocoord.experiments.final_tasks import policies

    label, _, path = policies(root)[controller][seed - 1]
    if not (root / path).is_file():
        raise FileNotFoundError(f"{label}: checkpoint {path} not found")
    return path


def missing_checkpoint(controller: str, seed: int) -> str | None:
    """``None`` when the policy can be loaded; otherwise why not (local, git-ignored files)."""
    try:
        checkpoint_for(controller, seed)
    except (OSError, KeyError, ValueError) as exc:
        return f"{type(exc).__name__}: {exc}"
    return None


# ------------------------------------------------------------------ demo set
DEMO_SET = Path("configs/demo/demo_set.toml")


@dataclass(frozen=True)
class DemoEntry:
    name: str
    case: str
    scenario: str  # "level:<name>" or a scenario TOML path
    seed: int
    requires: str = ""  # "local-data": needs the git-ignored processed Kaggle data

    def config(self, **kw: Any) -> ViewConfig:
        return ViewConfig(self.scenario, self.seed, **kw)


def load_demo_set(path: str | Path = DEMO_SET) -> list[DemoEntry]:
    import tomllib

    data = tomllib.loads(Path(path).read_text("utf-8"))
    entries = [DemoEntry(**d) for d in data["demo"]]
    for e in entries:
        refuse_test_seed(e.seed)
        if e.requires not in ("", "local-data"):
            raise ValueError(f"demo {e.name}: unknown requirement {e.requires!r}")
    return entries


def missing_local_data(entry: DemoEntry) -> str | None:
    """``None`` when the entry's scenario can be built; otherwise why not. Only entries marked
    ``requires = "local-data"`` can be missing data; any other failure is a real error."""
    if entry.requires != "local-data":
        return None
    try:
        scenario_spec(entry.config())
    except ScenarioError as exc:
        return f"local data not present: {exc}"
    return None


def refuse_test_seed(seed: int) -> None:
    """The viewer never runs a held-out E5/E6/E7 test seed (the data-scenario loader's rule)."""
    from robocoord.experiments.final_eval import TEST_BLOCKS

    for block, seeds in TEST_BLOCKS.items():
        if seed in seeds:
            raise ScenarioError(
                "seed",
                f"seed {seed} lies in the held-out test block {block} "
                f"({seeds.start}-{seeds.stop - 1}); the viewer refuses test seeds",
            )


def scenario_spec(cfg: ViewConfig) -> ScenarioSpec:
    refuse_test_seed(cfg.seed)
    if cfg.scenario.startswith("level:"):
        level = cfg.scenario.split(":", 1)[1]
        if level not in LEVELS:
            raise ScenarioError(
                "scenario", f"unknown level {level!r}; expected one of {list(LEVELS)}"
            )
        return LEVELS[level].sample(cfg.seed)
    return load_scenario(cfg.scenario, seed=cfg.seed)


# ------------------------------------------------------------------ live
class LiveSession:
    """The real engine, stepped one joint action at a time."""

    def __init__(self, cfg: ViewConfig, trace: str | Path | TraceWriter | None = None) -> None:
        """``trace``: a file path for the episode's trace, an existing :class:`TraceWriter`
        (the browser dashboard passes one that also keeps the records), or ``None``."""
        if cfg.supervisor and not cfg.learned:
            raise ValueError("R+S+D applies to learned controllers only")
        self.cfg = cfg
        ctrl = "ppo" if cfg.controller in ("mappo", "ippo") else cfg.controller
        task = EvalTask(
            ctrl, "full", cfg.seed, planner=cfg.planner, allocator=cfg.allocator,
            checkpoint=checkpoint_for(cfg.controller, cfg.policy_seed) if cfg.learned else None,
            supervisor="R+S" if cfg.supervisor else "off",
            deadlock=True if cfg.supervisor else None,
        )  # fmt: skip
        self.coord, self.ctrl, extras = evaluation._system(task)
        supervisor = None
        if cfg.supervisor:
            from robocoord.control.supervisor import ExecutionSupervisor, frozen_params

            supervisor = ExecutionSupervisor("R+S", frozen_params(cfg.planner))
        shield = None
        if cfg.shield:
            from robocoord.control.shield import Shield

            shield = Shield("predictive")
        self.spec = scenario_spec(cfg)  # before the trace file: a refused scenario writes nothing
        self.trace = (
            trace
            if isinstance(trace, TraceWriter)
            else TraceWriter(trace)
            if trace is not None
            else None
        )
        self.engine = Engine(self.spec, self.coord, shield=shield, supervisor=supervisor,
                             view_extras=extras, path_limit=6, trace=self.trace)  # fmt: skip
        self.initial_rows = self.engine.grid.to_rows()
        self.ctrl.reset(len(self.engine.robots))
        self.last: Any = None
        self.frame = self._frame()

    def step(self) -> Frame:
        e = self.engine
        if not e.done:
            view = e.prepare_step()
            self.last = e.apply_actions(self.ctrl.act(view))
            self.frame = self._frame()
            if self.frame.done and self.trace is not None:
                self.trace.close()
        return self.frame

    def close(self) -> None:
        """Flush and close the trace of a partial episode (idempotent)."""
        if self.trace is not None:
            self.trace.close()

    def _frame(self) -> Frame:
        e = self.engine
        try:
            paths = self.coord.reference_paths(40)
        except (AttributeError, AssertionError):
            paths = None
        m = e.summary().to_dict()
        out = self.last
        conflicts = [(ev.kind_code, tuple(ev.entities)) for ev in out.events] if out else []
        # the step's planner calls, exactly as the trace records them (read-only, no side effect)
        fields = getattr(self.coord, "trace_fields", None)
        plans = (fields() or {}).get("plans", []) if out and fields else []
        rows = e.grid.to_rows()
        return Frame(
            t=e.t,
            max_steps=e.max_steps,
            rows=rows,
            robots=[
                RobotState(
                    r.id,
                    r.position,
                    r.mode.value,
                    r.task,
                    r.goal(e.book.tasks),
                    list(paths[r.id]) if paths and paths[r.id] else None,
                )
                for r in e.robots
            ],
            obstacles=[o.position for o in e.obstacles],
            tasks=[
                TaskState(k.id, k.pickup, k.dropoff, k.priority, k.release, k.status.value, k.robot)
                for k in e.book.tasks.values()
            ],
            conflicts=conflicts,
            supervisor=[ev.robot for ev in out.supervisor_events] if out else [],
            shield=len(out.shield_events) if out else 0,
            done=e.done,
            deviated=deviated_robots(plans),
            shielded=sorted({ev.robot for ev in out.shield_events}) if out else [],
            event_cells=changed_cells(self.initial_rows, rows),
            num_priorities=self.spec.num_priorities,
            hud={
                "delivered": m["tasks_delivered"],
                "released": m["tasks_released"],
                "completion": m["completion_rate"],
                "conflicts": m["conflicts_total"],
                "collisions": m["physical_collisions"],
                "planner_calls": (m["extra"].get("planning") or {}).get("calls"),
                "supervisor_changes": (m["extra"].get("supervisor") or {}).get(
                    "modified_robot_steps"
                ),
                "shield_interventions": (m["extra"].get("shield") or {}).get("interventions"),
            },
        )


# ------------------------------------------------------------------ replay
class ReplaySession:
    """Frames rebuilt from a trace; random access by index (0 = initial state)."""

    def __init__(self, path: str | Path) -> None:
        lines = [json.loads(x) for x in Path(path).read_text("utf-8").splitlines() if x.strip()]
        if not lines or lines[0].get("type") != "header":
            raise ValueError(f"{path}: not a robocoord trace (no header record)")
        self.frames = self._build(lines[0], [x for x in lines[1:] if x.get("type") == "step"])
        # The engine writes the summary record only when the episode ends; a trace closed
        # earlier (viewer stopped mid-episode) replays as not completed.
        self.complete = any(x.get("type") == "summary" for x in lines[1:])
        self.frames[-1].done = self.complete

    @staticmethod
    def _build(head: dict[str, Any], steps: Sequence[dict[str, Any]]) -> list[Frame]:
        initial = list(head["map"])
        rows = list(initial)
        h = len(rows)
        num_priorities = int(head.get("num_priorities", 3))
        tasks = {
            int(t[0]): TaskState(int(t[0]), (t[1], t[2]), (t[3], t[4]), int(t[5]), int(t[6]),
                                 "unreleased")
            for t in head["tasks"]
        }  # fmt: skip
        robots = [RobotState(i, (p[0], p[1]), "idle", None) for i, p in enumerate(head["robots"])]
        obstacles = [(o[0], o[1]) for o in head["obstacles"]]
        counts = {"delivered": 0, "released": 0, "conflicts": 0}

        def snap(t: int, extra: dict[str, Any]) -> Frame:
            return Frame(t, int(head["max_steps"]), list(rows),
                         [RobotState(r.id, r.pos, r.mode, r.task) for r in robots], list(obstacles),
                         [TaskState(**vars(k)) for k in tasks.values()], hud=dict(counts),
                         paths_available=False, event_cells=changed_cells(initial, rows),
                         num_priorities=num_priorities, **extra)  # fmt: skip

        frames = [snap(0, {})]
        for rec in steps:
            for j, px, py, dx, dy, pr, rel in rec.get("new_tasks", []):
                tasks[int(j)] = TaskState(int(j), (px, py), (dx, dy), int(pr), int(rel), "pending")
            for j in rec.get("released", []):
                tasks[int(j)].status = "pending"
                counts["released"] += 1
            for rid, j in rec.get("assigned", []):
                tasks[int(j)].status, tasks[int(j)].robot = "assigned", int(rid)
            for rid in rec.get("unassigned", []):
                for k in tasks.values():
                    if k.robot == rid and k.status == "assigned":
                        k.status, k.robot = "pending", None
            for _, j in rec.get("picked", []):
                tasks[int(j)].status = "picked"
            for _, j in rec.get("delivered", []):
                tasks[int(j)].status = "delivered"
                counts["delivered"] += 1
            for x, y, kind in rec.get("map_events", []):
                r = list(rows[h - 1 - y])
                r[x] = "@" if kind == "block" else "."
                rows[h - 1 - y] = "".join(r)
            for i, (x, y, code, task) in enumerate(rec["robots"]):
                robots[i] = RobotState(i, (x, y), MODE[code], None if task < 0 else int(task))
            # The robots' task fields are authoritative (a robot can be unassigned and given a
            # new task within one step): reconcile the pre-pickup assignments with them.
            holding = {r.task: r.id for r in robots if r.task is not None and r.mode == "to_pickup"}
            for k in tasks.values():
                if k.status == "assigned" and holding.get(k.id) != k.robot:
                    k.status, k.robot = "pending", None
            for j, rid in holding.items():
                tasks[j].status, tasks[j].robot = "assigned", rid
            obstacles = [(o[0], o[1]) for o in rec["obstacles"]]
            events = [(e[0], tuple(e[1])) for e in rec.get("events", [])]
            counts["conflicts"] += len(events)
            sup = [int(s[0]) for s in rec.get("supervisor", [])]
            shield = rec.get("shield", [])
            frames.append(snap(int(rec["t"]), {
                "conflicts": events, "supervisor": sup, "shield": len(shield),
                "shielded": sorted({int(s[0]) for s in shield}),
                "deviated": deviated_robots(rec.get("plans", [])),
            }))  # fmt: skip
        return frames
