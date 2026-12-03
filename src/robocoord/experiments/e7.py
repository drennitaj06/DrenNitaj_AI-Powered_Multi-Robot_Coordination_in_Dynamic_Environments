"""E7 (Issue #7; protocol Revision 4 §9, A13): scenario families, arms, task list and checks.

**Families (3).** Every family is an object with ``sample(σ) -> ScenarioSpec`` that is a pure
function of σ (and of frozen inputs), registered with the shared runner
(:mod:`robocoord.experiments.final_eval`) under its level name:

* ``e7-synthetic`` — ``LEVELS["full"]`` itself (the approved synthetic family; identical object).
* ``e7-nyc`` — :class:`robocoord.data.nyc.NycTaskSource` (Stage 2, fidelity PASS).
* ``e7-maze`` — :class:`MazeFamily`: the 10 E7 imperfect mazes (d = 21, 43 × 43) of
  ``data/processed/mazes/selection.json`` (``e7_pool``). The maze of σ is
  ``pool[default_rng([crc32(b"issue7-maze-map"), σ]).integers(10)]``; everything else is
  generated **exactly as** ``e5_scenario(σ, "full", …)`` with the ``LEVELS["full"]`` parameters
  and the same random streams (robots ``_rng(σ, 2, N)``, tasks ``_rng(σ, 5)``, obstacles
  ``_rng(σ, 3)``, map events ``_rng(σ, 4)``), with the random-density map replaced by the maze.

**Arms (6)**, A\\* and auction: reference; baseline; MADQL seed 2 OFF; MADQL seed 2 R+S+D;
MAPPO seed 3 OFF; MAPPO seed 3 R+S+D. **Seeds** 20 300–20 349 (block ``E7``). 900 tasks.

**Pairing.** The scenario of an episode is ``LEVELS[family].sample(σ)``: it depends on the
family and σ only, never on the arm, so the six arms of one (family, σ) start from the same
``ScenarioSpec`` (the runner records its ``instance_sha256`` and the analysis refuses
mismatches). Scenario generation uses its own seeded generators (no global RNG); the engine's
runtime streams are seeded from ``spec.seed`` = σ, as in every earlier paired experiment, and
stay identical across arms until the trajectories differ (protocol §8.5).
"""

from __future__ import annotations

import json
import zlib
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

from robocoord.core.grid import OccupancyGrid
from robocoord.core.mapio import load_movingai_map
from robocoord.data import manifest
from robocoord.experiments.allocation_runs import _rng, _robots_and_free
from robocoord.marl.evaluation import EvalTask
from robocoord.marl.scenarios import LEVELS, ScenarioDist
from robocoord.scenario.spec import (
    ArrivalSpec,
    MapEventSpec,
    ObstacleSpec,
    ScenarioSpec,
    TaskSpec,
)

from .final_eval import TEST_BLOCKS

SYNTHETIC, NYC, MAZE = "e7-synthetic", "e7-nyc", "e7-maze"
FAMILIES = (SYNTHETIC, NYC, MAZE)
MAZE_SELECTION = Path("data/processed/mazes/selection.json")
MAZE_MANIFEST = Path("data/manifests/mazes.json")
NYC_PROCESSED = Path("data/processed/nyc-taxi")
NYC_MANIFEST = Path("data/manifests/nyc-taxi.json")
FIDELITY_TOML = Path("configs/data/fidelity.toml")
#: Per-episode wall-clock cap. Not fixed by the protocol for E7; E7 is analysed "as E5", so E5's
#: 900 s (``final_eval.E5_CAP_S``) is proposed and must be approved before the campaign.
E7_CAP_S = 900.0


# ------------------------------------------------------------------ maze family
def maze_scenario(sigma: int, grid: OccupancyGrid, name: str,
                  dist: ScenarioDist = LEVELS["full"]) -> ScenarioSpec:  # fmt: skip
    """``e5_scenario(σ, "full", …)`` with ``grid`` in place of the random-density map: the same
    parameters (from ``dist``) and the same random streams, line for line."""
    p = dist.parameters(sigma)
    robots, obstacles = int(p["robots"]), int(p["obstacles"])
    starts, free = _robots_and_free(grid, sigma, robots)
    place = _rng(sigma, 5)
    tasks: list[TaskSpec] = []
    for _ in range(dist.tasks_per_robot * robots):
        a, b = place.choice(len(free), size=2, replace=False)
        tasks.append(TaskSpec(free[int(a)], free[int(b)], int(place.integers(1, 4)), 0))
    obs: list[ObstacleSpec] = []
    obs_rng = _rng(sigma, 3)
    candidates = [c for c in free if c not in set(starts)]
    for j, i in enumerate(obs_rng.choice(len(candidates), size=obstacles, replace=False)):
        cell = candidates[int(i)]
        if j % 2 == 0:
            obs.append(ObstacleSpec(cell, "random_walk"))
        else:
            far = free[int(obs_rng.integers(len(free)))]
            obs.append(ObstacleSpec(cell, "patrol", (cell, far)))
    events: list[MapEventSpec] = []
    ev_rng = _rng(sigma, 4)
    for _ in range(dist.n_events):
        t0 = int(ev_rng.integers(5, dist.max_steps // 2))
        cell = free[int(ev_rng.integers(len(free)))]
        events.append(MapEventSpec(t0, cell, True))
        events.append(MapEventSpec(t0 + dist.event_duration, cell, False))
    events.sort(key=lambda e: (e.time, e.cell, not e.block))
    spec = ScenarioSpec(
        name=name, grid=grid, robots=tuple(starts), seed=sigma, max_steps=dist.max_steps,
        obstacles=tuple(obs), tasks=tuple(tasks), map_events=tuple(events),
        arrivals=ArrivalSpec("bernoulli", dist.arrival_rate, (0.5, 0.3, 0.2),
                             dist.arrivals_until),
    )  # fmt: skip
    spec.validate()
    return spec


class MazeIntegrityError(RuntimeError):
    """The E7 maze pool differs from the approved, manifested selection."""


@dataclass
class MazeFamily:
    """E7 maze family (§9): 10 imperfect d = 21 mazes, maze of σ drawn from its own stream."""

    pool: tuple[str, ...]
    grids: tuple[OccupancyGrid, ...]
    tag: str = "issue7-maze-map"

    @classmethod
    def load(cls, root: Path = Path(), toml: Path = FIDELITY_TOML) -> MazeFamily:
        import tomllib

        cfg = tomllib.loads((root / toml).read_text("utf-8"))["mazes"]
        sel_path, man_path = root / MAZE_SELECTION, root / MAZE_MANIFEST
        sel = json.loads(sel_path.read_text("utf-8"))
        man = json.loads(man_path.read_text("utf-8"))
        e7 = sel["e7"]
        pool = tuple(sel["e7_pool"])
        problems = []
        if man.get("selection", {}).get("sha256") != manifest.sha256_file(sel_path):
            problems.append("selection.json differs from the manifest")
        if (e7["kind"], e7["requested_d"], e7["actual_d"], e7["substituted"]) != (
                cfg["e7_kind"], cfg["e7_requested_d"], cfg["e7_requested_d"], False):  # fmt: skip
            problems.append(f"E7 pool is not {cfg['e7_kind']} d = {cfg['e7_requested_d']}: {e7}")
        if len(pool) != int(cfg["e7_pool_size"]) or len(set(pool)) != len(pool):
            problems.append(f"E7 pool has {len(pool)} entries ({len(set(pool))} distinct)")
        e1 = {m for v in sel["maps_by_side"].values() for m in v}
        if e1 & set(pool):
            problems.append("E7 pool overlaps the E1-maze selection")
        for m in pool:
            if manifest.sha256_file(sel_path.parent / m) != man["processed_files"].get(m):
                problems.append(f"{m} differs from the manifest")
        if problems:
            raise MazeIntegrityError("; ".join(problems))
        grids = tuple(load_movingai_map(sel_path.parent / m) for m in pool)
        side = 2 * int(cfg["e7_requested_d"]) + 1
        if any((g.width, g.height) != (side, side) for g in grids):
            raise MazeIntegrityError(f"an E7 maze is not {side} × {side}")
        return cls(pool, grids, str(cfg["e7_map_rng_tag"]))

    def maze_index(self, sigma: int) -> int:
        rng = np.random.default_rng([zlib.crc32(self.tag.encode()), sigma])
        return int(rng.integers(len(self.pool)))

    def sample(self, sigma: int) -> ScenarioSpec:
        i = self.maze_index(sigma)
        return maze_scenario(sigma, self.grids[i], f"e7-maze-s{sigma}-m{i}")


def e7_sources(root: Path = Path()) -> dict[str, Any]:
    """The three families for the runner's scenario registry (local data required)."""
    from robocoord.data.nyc import NycTaskSource

    return {
        SYNTHETIC: LEVELS["full"],
        NYC: NycTaskSource(root / NYC_PROCESSED, root / NYC_MANIFEST, root / FIDELITY_TOML),
        MAZE: MazeFamily.load(root),
    }


# ------------------------------------------------------------------ arms and task list
@dataclass(frozen=True)
class Arm:
    name: str
    controller: str
    label: str
    checkpoint_family: str | None  # None: rule-based
    rsd: bool


ARMS: tuple[Arm, ...] = (
    Arm("reference", "reference", "reference", None, False),
    Arm("baseline", "baseline", "baseline", None, False),
    Arm("madql-s2-off", "madql", "madql-hist-s2", "madql", False),
    Arm("madql-s2-rsd", "madql", "madql-hist-s2", "madql", True),
    Arm("mappo-s3-off", "ppo", "mappo-v5-s3", "mappo", False),
    Arm("mappo-s3-rsd", "ppo", "mappo-v5-s3", "mappo", True),
)


def _task(arm: Arm, family: str, seed: int, block: str, checkpoints: dict[str, str]) -> EvalTask:
    extra: dict[str, Any] = {"supervisor": "R+S", "deadlock": True} if arm.rsd else {}
    ck = checkpoints[arm.checkpoint_family] if arm.checkpoint_family else None
    return EvalTask(arm.controller, family, seed, planner="astar", allocator="auction",
                    block=block, checkpoint=ck, label=arm.label, **extra)  # fmt: skip


def _checkpoints(root: Path) -> dict[str, str]:
    from .final_tasks import MEDIAN_SEED, policies

    p = policies(root)
    return {fam: p[fam][MEDIAN_SEED[fam] - 1][2] for fam in ("madql", "mappo")}


def e7_tasks(root: Path = Path(), seeds: Sequence[int] | None = None,
             block: str = "E7") -> list[EvalTask]:  # fmt: skip
    """The 900 E7 tasks (3 families × 6 arms × seeds 20 300–20 349), or the same design on other
    ``seeds`` / ``block`` (smoke)."""
    ck = _checkpoints(root)
    seeds = list(TEST_BLOCKS["E7"]) if seeds is None else list(seeds)
    return [_task(a, f, s, block, ck) for f in FAMILIES for a in ARMS for s in seeds]


def arm_of(task: EvalTask | dict[str, Any]) -> str:
    """Arm name of a task (or of a record's task fields)."""
    t = task if isinstance(task, dict) else asdict(task)
    rsd = t.get("supervisor", "off") != "off"
    for a in ARMS:
        if a.controller == t["controller"] and a.label == t["label"] and a.rsd == rsd:
            return a.name
    raise ValueError(f"not an E7 arm: {t.get('controller')} / {t.get('label')}")


def validate_manifest(tasks: Sequence[EvalTask],
                      seeds: Sequence[int] | None = None) -> dict[str, Any]:  # fmt: skip
    """Every (family, arm, seed) of the design exactly once; nothing else."""
    from .final_eval import task_key

    seeds = list(TEST_BLOCKS["E7"]) if seeds is None else list(seeds)
    expected = {(f, a.name, s) for f in FAMILIES for a in ARMS for s in seeds}
    got = Counter((t.level, arm_of(t), t.seed) for t in tasks)
    keys = [task_key(t) for t in tasks]
    return {
        "expected": len(expected), "actual": len(tasks), "distinct": len(got),
        "missing": sorted(expected - set(got)),
        "duplicates": sorted(k for k, v in got.items() if v > 1),
        "unexpected": sorted(set(got) - expected),
        "duplicate_task_keys": len(keys) - len(set(keys)),
        "planners": sorted({t.planner for t in tasks}),
        "allocators": sorted({t.allocator for t in tasks}),
        "blocks": sorted({t.block for t in tasks}),
        "ok": len(tasks) == len(expected) == len(got) and set(got) == expected
        and len(set(keys)) == len(keys),
    }  # fmt: skip


__all__ = ["ARMS", "E7_CAP_S", "FAMILIES", "MazeFamily", "MazeIntegrityError", "arm_of",
           "e7_sources", "e7_tasks", "maze_scenario", "validate_manifest"]  # fmt: skip
