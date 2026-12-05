"""AC-8 complexity-scaling harness (Issue #8): measured scaling for the rows of ``docs/04`` §9
that had no measurement or one size only (``04`` §9.1).

Two kinds of measurement, both on one machine and one process:

* **Isolated micro-benchmarks** call one function on synthetic inputs whose size parameter is
  controlled exactly: BFS distance field (V), conflict detection + arbitration (N, with K = N/2
  obstacles), supercover traversal and weighted segment cost (segment length l), MADQL update
  (batch B; parameter count P), PPO update (samples n = E·N·T_r; parameter count P).
* **In-engine component timing** runs real engine episodes (A*, auction, ``obstacles``
  dynamics, 64 × 64 map with 15 % static obstacles, 16 moving obstacles) for a range of team sizes
  N and wraps each component, as ``experiments/perf.py`` does for NFR-PERF-1: baseline
  controller, reference follower, predictive shield, path monitor (its planner queries timed
  separately and subtracted), deadlock resolver, endpoint recovery, Execution Supervisor (mode
  ``full``, with the reference follower as the proposing controller) and observation build. A
  second sweep varies the map size at N = 8 for the observation build.

Analysis: for each series, a least-squares line through ``log(median time)`` against
``log(size)``. A fitted exponent is reported only when there are at least 4 sizes spanning at
least one decade and every median is at least 10× the measured timer overhead; otherwise the
series is reported without a fit. A fitted exponent describes the measured range only and is not
an asymptotic bound; an exponent below the bound's exponent is *consistent* with the bound.

Raw samples (every timed call or step) go to ``<out>/samples.csv``; ``summary.json`` and
``tables.md`` hold the per-size statistics and the fits. An existing output directory is never
replaced unless ``--overwrite`` is given.

Run: ``python tools/complexity/bench.py --out results/complexity/<run-id>``
(``--quick`` for a seconds-long smoke run with tiny sizes; used by the tests).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import platform
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np

from robocoord.allocation.auction import AuctionAllocator
from robocoord.control.baseline import BaselineController
from robocoord.control.reference import ReferenceFollower
from robocoord.control.shield import Shield
from robocoord.control.supervisor import ExecutionSupervisor
from robocoord.core.distance import bfs_distance_field
from robocoord.core.grid import OccupancyGrid
from robocoord.core.types import Action, Cell, add
from robocoord.experiments.allocation_runs import e5_scenario
from robocoord.experiments.perf import power_state
from robocoord.experiments.records import environment_info
from robocoord.planning import make_planner
from robocoord.planning import monitor as monitor_module
from robocoord.planning.coordinator import AllocationCoordinator
from robocoord.planning.deadlock import DetourParams
from robocoord.planning.endpoint import EndpointParams
from robocoord.planning.geometry import segment_cost, traverse
from robocoord.scenario.generators import random_density
from robocoord.sim.conflicts import arbitrate, detect_conflicts
from robocoord.sim.engine import VIEW_EXTRAS, Engine
from robocoord.sim.view import WorldView

SEEDS = (30500, 30501, 30502)  # the micro-benchmark seed range of NFR-PERF-1 (not test seeds)
ACTIONS = tuple(Action)
T975 = {1: 12.71, 2: 4.30, 3: 3.18, 4: 2.78, 5: 2.57, 6: 2.45, 7: 2.36, 8: 2.31, 9: 2.26, 10: 2.23}


@dataclass
class Plan:
    """Sizes of every series (``quick`` = tiny sizes for the smoke test)."""

    bfs_sides: tuple[int, ...] = (16, 32, 64, 128, 256)
    conflict_n: tuple[int, ...] = (8, 32, 128, 512, 2048)
    segment_len: tuple[int, ...] = (1, 4, 16, 64, 256, 1024)
    madql_batch: tuple[int, ...] = (32, 64, 128, 256, 512, 1024)
    madql_width: tuple[int, ...] = (32, 64, 128, 256, 512)
    ppo_samples: tuple[int, ...] = (500, 1000, 2000, 4000, 8000)
    ppo_width: tuple[int, ...] = (32, 64, 128, 256, 512)
    engine_n: tuple[int, ...] = (4, 8, 16, 32, 64, 128)
    engine_size: int = 64
    engine_steps: int = 120
    obs_sides: tuple[int, ...] = (16, 32, 64, 128)
    seeds: tuple[int, ...] = SEEDS
    min_time: float = 0.3  # seconds of repeated calls per size (isolated benchmarks)
    torch_threads: int = 1

    @classmethod
    def quick(cls) -> Plan:
        return cls(
            bfs_sides=(8, 16, 32, 64),
            conflict_n=(4, 8, 16, 32),
            segment_len=(1, 4, 16, 64),
            madql_batch=(8, 16, 32, 64),
            madql_width=(8, 16, 32, 64),
            ppo_samples=(40, 80, 160, 320),
            ppo_width=(8, 16, 32, 64),
            engine_n=(2, 4),
            engine_size=16,
            engine_steps=8,
            obs_sides=(12, 16),
            seeds=(30500,),
            min_time=0.01,
        )


@dataclass
class Recorder:
    """Every timed sample: (series, size, extra-size label, seconds, run-local metadata)."""

    rows: list[dict[str, Any]] = field(default_factory=list)

    def add(self, series: str, size: float, seconds: float, **meta: Any) -> None:
        self.rows.append({"series": series, "size": size, "seconds": seconds, **meta})


# --------------------------------------------------------------------------- timing helpers


def timer_overhead(reps: int = 20_000) -> dict[str, float]:
    """Median cost of one empty timed region, and the clock's stated resolution."""
    samples = np.empty(reps)
    for i in range(reps):
        t0 = time.perf_counter()
        samples[i] = time.perf_counter() - t0
    return {
        "overhead_median_s": float(np.median(samples)),
        "overhead_p99_s": float(np.percentile(samples, 99)),
        "resolution_s": float(time.get_clock_info("perf_counter").resolution),
    }


def round_robin(
    rec: Recorder,
    series: str,
    cases: Mapping[float, Sequence[Callable[[], Any]]],
    min_time: float,
    seed: int,
    min_calls: int = 10,
) -> None:
    """Warm up every call once, then run rounds over all sizes in a freshly shuffled order until
    every size has had ``min_time`` seconds and ``min_calls`` timed calls (at least one round;
    a size whose calls are slow is repeated until it has enough samples). Interleaving the
    sizes keeps slow drift of the machine (power state, temperature) from correlating with size."""
    for calls in cases.values():
        for c in calls:
            c()
    rng = np.random.default_rng([seed, 99])
    spent = dict.fromkeys(cases, 0.0)
    count = dict.fromkeys(cases, 0)

    def done(size: float) -> bool:
        return spent[size] >= min_time and count[size] >= min_calls

    rnd = 0
    while rnd == 0 or not all(done(z) for z in cases):
        order = list(cases)
        rng.shuffle(order)
        for size in order:
            if rnd > 0 and done(size):
                continue
            for k, c in enumerate(cases[size]):
                t0 = time.perf_counter()
                c()
                dt = time.perf_counter() - t0
                spent[size] += dt
                count[size] += 1
                rec.add(series, size, dt, case=k, cycle=rnd)
        rnd += 1


# --------------------------------------------------------------------------- isolated rows


def bench_bfs(rec: Recorder, plan: Plan) -> None:
    """BFS distance field, ``04`` §2.1: O(V). V = number of free cells (15 % static density)."""
    cases: dict[float, list[Callable[[], Any]]] = {}
    for side in plan.bfs_sides:
        calls: list[Callable[[], Any]] = []
        free_counts = []
        for seed in plan.seeds:
            rng = np.random.default_rng([seed, side, 1])
            grid = random_density(side, side, 0.15, rng)
            free = [(x, y) for y in range(side) for x in range(side) if grid.is_free((x, y))]
            free_counts.append(len(free))
            for j in rng.choice(len(free), size=min(5, len(free)), replace=False):
                tgt = free[int(j)]
                calls.append(partial(bfs_distance_field, grid, tgt))
        cases[float(np.mean(free_counts))] = calls
    round_robin(rec, "bfs_field", cases, plan.min_time, plan.seeds[0])


def _conflict_instance(n: int, rng: np.random.Generator) -> Callable[[], Any]:
    side = max(4, math.ceil(math.sqrt(n * 12)))  # robots + obstacles occupy ≈ 1/8 of the cells
    grid = OccupancyGrid(np.zeros((side, side), dtype=bool))
    k = n // 2
    cells = rng.choice(side * side, size=n + k, replace=False)
    pos: list[Cell] = [(int(c) % side, int(c) // side) for c in cells[:n]]
    obs: list[Cell] = [(int(c) % side, int(c) // side) for c in cells[n:]]
    proposal = [ACTIONS[int(a)] for a in rng.integers(0, len(ACTIONS), size=n)]
    nxt = []
    for o in obs:
        cand = add(o, ACTIONS[int(rng.integers(0, len(ACTIONS)))].delta)
        nxt.append(cand if grid.in_bounds(cand) else o)

    def call() -> Any:
        ev = detect_conflicts(0, pos, proposal, obs, nxt, grid)
        return arbitrate(pos, proposal, ev)

    return call


def bench_conflicts(rec: Recorder, plan: Plan) -> None:
    """Conflict detection + arbitration, ``04`` §1: O(N + K) expected per step (hashing)."""
    cases: dict[float, list[Callable[[], Any]]] = {}
    for n in plan.conflict_n:
        rng = np.random.default_rng([plan.seeds[0], n, 2])
        cases[float(n)] = [_conflict_instance(n, rng) for _ in range(10)]
    round_robin(rec, "conflict_detect_arbitrate", cases, plan.min_time, plan.seeds[0])


def bench_segments(rec: Recorder, plan: Plan) -> None:
    """Supercover traversal and weighted segment cost, ``04`` §3.3: O(l + 1) for l cells."""
    width = height = max(plan.segment_len) + 8
    free_flat = [True] * (width * height)
    rng = np.random.default_rng([plan.seeds[0], 3])
    tcases: dict[float, list[Callable[[], Any]]] = {}
    ccases: dict[float, list[Callable[[], Any]]] = {}
    for length in plan.segment_len:
        trav: list[Callable[[], Any]] = []
        cost: list[Callable[[], Any]] = []
        for _ in range(20):
            ang = rng.uniform(0.05, math.pi / 2 - 0.05)  # non-axis-aligned: both axes advance
            p = (rng.uniform(2.0, 3.0), rng.uniform(2.0, 3.0))
            q = (p[0] + length * math.cos(ang), p[1] + length * math.sin(ang))
            trav.append(partial(traverse, p, q))
            cost.append(partial(segment_cost, p, q, free_flat, width, height, frozenset(), 2.0))
        tcases[float(length)], ccases[float(length)] = trav, cost
    round_robin(rec, "supercover_traverse", tcases, plan.min_time, plan.seeds[0])
    round_robin(rec, "segment_cost", ccases, plan.min_time, plan.seeds[0])


def _param_count(net: Any) -> int:
    return int(sum(p.numel() for p in net.parameters()))


def bench_madql(rec: Recorder, plan: Plan) -> dict[str, Any]:
    """MADQL gradient update, ``04`` §6: O(B·P). Synthetic batches of the real observation size."""
    import torch

    from robocoord.marl.config import ObsParams
    from robocoord.marl.madql import MADQL, MADQLParams
    from robocoord.marl.observation import ObservationBuilder
    from robocoord.marl.replay import Batch

    torch.set_num_threads(plan.torch_threads)
    d = ObservationBuilder(ObsParams()).dim
    info: dict[str, Any] = {"obs_dim": d, "params_by_width": {}}

    def batch(b: int, rng: np.random.Generator) -> Batch:
        return Batch(
            obs=rng.random((b, d), dtype=np.float32),
            actions=rng.integers(0, 5, size=b).astype(np.int64),
            rewards=rng.standard_normal(b).astype(np.float32),
            next_obs=rng.random((b, d), dtype=np.float32),
            next_masks=np.ones((b, 5), dtype=bool),
            dones=np.zeros(b, dtype=np.float32),
        )

    rng = np.random.default_rng([plan.seeds[0], 4])
    torch.manual_seed(plan.seeds[0])
    base = MADQL(d, MADQLParams(hidden=(256, 256)))
    info["params_default"] = _param_count(base.q)
    bcases: dict[float, list[Callable[[], Any]]] = {}
    for b in plan.madql_batch:
        bt_b = batch(b, rng)
        bcases[float(b)] = [partial(base.update, bt_b)]
    round_robin(rec, "madql_update_batch", bcases, plan.min_time, plan.seeds[0])
    bt = batch(256 if max(plan.madql_batch) >= 256 else max(plan.madql_batch), rng)
    pcases: dict[float, list[Callable[[], Any]]] = {}
    for w in plan.madql_width:
        learner = MADQL(d, MADQLParams(hidden=(w, w)))
        p = _param_count(learner.q)
        info["params_by_width"][w] = p
        pcases[float(p)] = [partial(learner.update, bt)]
    round_robin(rec, "madql_update_params", pcases, plan.min_time, plan.seeds[0])
    info["batch_for_param_sweep"] = int(bt.obs.shape[0])
    return info


def bench_ppo(rec: Recorder, plan: Plan) -> dict[str, Any]:
    """PPO update (one iteration's K epochs × minibatches), ``04`` §7: O(K·E·N·T_r·(P_π + P_V)).
    IPPO (no global state), K = 4 epochs, 4 minibatches, ``target_kl`` off so every epoch runs."""
    import torch

    from robocoord.marl.config import ObsParams
    from robocoord.marl.observation import ObservationBuilder
    from robocoord.marl.ppo import PPO, PPOParams
    from robocoord.marl.rollout import Samples

    torch.set_num_threads(plan.torch_threads)
    d = ObservationBuilder(ObsParams()).dim
    info: dict[str, Any] = {"obs_dim": d, "params_by_width": {}}

    def samples(n: int, rng: np.random.Generator) -> Samples:
        return Samples(
            obs=rng.random((n, d), dtype=np.float32),
            masks=np.ones((n, 5), dtype=bool),
            actions=rng.integers(0, 5, size=n).astype(np.int64),
            logp=np.full(n, -math.log(5), dtype=np.float32),
            values=rng.standard_normal(n).astype(np.float32),
            advantages=rng.standard_normal(n).astype(np.float32),
            returns=rng.standard_normal(n).astype(np.float32),
            states=None,
        )

    def learner(w: int) -> PPO:
        return PPO(
            d, PPOParams(variant="ippo", target_kl=None, hidden=(w, w), critic_hidden=(w, w))
        )

    rng = np.random.default_rng([plan.seeds[0], 5])
    torch.manual_seed(plan.seeds[0])
    base = learner(256)
    info["params_default"] = _param_count(base.actor) + _param_count(base.critic)
    scases: dict[float, list[Callable[[], Any]]] = {}
    for n in plan.ppo_samples:
        s_n = samples(n, rng)
        scases[float(n)] = [partial(base.update, s_n, rng)]
    round_robin(rec, "ppo_update_samples", scases, plan.min_time, plan.seeds[0])
    n_fix = 2000 if max(plan.ppo_samples) >= 2000 else max(plan.ppo_samples)
    s = samples(n_fix, rng)
    pcases: dict[float, list[Callable[[], Any]]] = {}
    for w in plan.ppo_width:
        lr = learner(w)
        p = _param_count(lr.actor) + _param_count(lr.critic)
        info["params_by_width"][w] = p
        pcases[float(p)] = [partial(lr.update, s, rng)]
    round_robin(rec, "ppo_update_params", pcases, plan.min_time, plan.seeds[0])
    info["samples_for_param_sweep"] = n_fix
    return info


# --------------------------------------------------------------------------- in-engine rows


@contextmanager
def _patched_monitor(acc: dict[str, float]) -> Iterator[None]:
    """Time the path monitor's planner queries (constraint build + procedure) separately."""
    names = ("plan_with_procedure",)
    saved = {n: getattr(monitor_module, n) for n in names}
    try:
        for n in names:
            fn = saved[n]

            def wrapped(*a: Any, _fn: Any = fn, **kw: Any) -> Any:
                t0 = time.perf_counter()
                try:
                    return _fn(*a, **kw)
                finally:
                    acc["monitor_planner"] += time.perf_counter() - t0

            setattr(monitor_module, n, wrapped)
        yield
    finally:
        for n, fn in saved.items():
            setattr(monitor_module, n, fn)


def _timed(acc: dict[str, float], name: str, fn: Callable[..., Any]) -> Callable[..., Any]:
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        t0 = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            acc[name] += time.perf_counter() - t0

    return wrapper


def _scenario(seed: int, size: int, robots: int, steps: int) -> Any:
    return e5_scenario(
        seed,
        "obstacles",
        size=size,
        density=0.15,
        robots=robots,
        tasks_per_robot=2,
        obstacles=16 if size >= 32 else 4,
        max_steps=steps,
        arrival_rate=0.0,
        arrivals_until=0,
    )


def _run_baseline(rec: Recorder, seed: int, size: int, n: int, steps: int) -> dict[str, Any]:
    spec = _scenario(seed, size, n, steps)
    coord = AllocationCoordinator(
        make_planner("astar"),
        AuctionAllocator(),
        deadlock=DetourParams(),
        endpoint=EndpointParams(),
    )
    ctrl, shield = BaselineController(), Shield("predictive")
    eng = Engine(spec, coord, shield=shield)
    ctrl.reset(len(eng.robots))
    acc: dict[str, float] = defaultdict(float)
    assert coord.monitor is not None and coord.resolver is not None and coord.endpoint is not None
    coord.monitor.update = _timed(acc, "monitor_total", coord.monitor.update)  # type: ignore[method-assign]
    coord.resolver.observe = _timed(acc, "deadlock_resolver", coord.resolver.observe)  # type: ignore[method-assign]
    coord.resolver.overrides = _timed(acc, "deadlock_resolver", coord.resolver.overrides)  # type: ignore[method-assign]
    coord.endpoint.observe = _timed(acc, "endpoint_recovery", coord.endpoint.observe)  # type: ignore[method-assign]
    coord.endpoint.overrides = _timed(acc, "endpoint_recovery", coord.endpoint.overrides)  # type: ignore[method-assign]
    shield.apply = _timed(acc, "shield", shield.apply)  # type: ignore[method-assign]
    act = _timed(acc, "baseline_controller", ctrl.act)
    with _patched_monitor(acc):
        while not eng.done:
            acc.clear()
            eng.step(act)
            busy = sum(r.task is not None for r in eng.robots)
            acc["path_monitor"] = acc["monitor_total"] - acc["monitor_planner"]
            for key in (
                "baseline_controller",
                "shield",
                "path_monitor",
                "deadlock_resolver",
                "endpoint_recovery",
            ):
                rec.add(
                    key,
                    float(n),
                    acc[key],
                    seed=seed,
                    t=eng.t,
                    busy=busy,
                    obstacles=len(eng.obstacles),
                    map=size,
                )
    s = eng.summary()
    return {"steps": eng.t, "delivered": s.tasks_delivered, "physical": s.physical_collisions}


def _run_supervised(
    rec: Recorder, seed: int, size: int, n: int, steps: int, series_size: str
) -> dict[str, Any]:
    from robocoord.marl.config import ObsParams
    from robocoord.marl.observation import ObservationBuilder

    spec = _scenario(seed, size, n, steps)
    coord = AllocationCoordinator(
        make_planner("astar"), AuctionAllocator(), endpoint=EndpointParams()
    )
    sup = ExecutionSupervisor("full")
    eng = Engine(spec, coord, view_extras=VIEW_EXTRAS, path_limit=6, supervisor=sup)
    rf = ReferenceFollower()
    rf.reset(len(eng.robots))
    builder = ObservationBuilder(ObsParams())
    acc: dict[str, float] = defaultdict(float)
    sup.apply = _timed(acc, "supervisor", sup.apply)  # type: ignore[method-assign]

    def act(view: WorldView) -> dict[int, Action]:
        t0 = time.perf_counter()
        builder.build(view)
        acc["observation_build"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        out = rf.act(view)
        acc["reference_follower"] += time.perf_counter() - t0
        return out

    keys = (
        ("observation_build",)
        if series_size == "map"
        else ("reference_follower", "supervisor", "observation_build")
    )
    while not eng.done:
        acc.clear()
        eng.step(act)
        busy = sum(r.task is not None for r in eng.robots)
        free = int((~eng.grid.blocked).sum())
        for key in keys:
            name = key if series_size == "n" else f"{key}_by_V"
            # by map: the size is the number of cells W·H (V ≈ 0.85 W·H at 15 % density); the
            # free-cell count of each instance is kept in the sample row
            size_value = float(n) if series_size == "n" else float(size * size)
            rec.add(
                name,
                size_value,
                acc[key],
                seed=seed,
                t=eng.t,
                busy=busy,
                obstacles=len(eng.obstacles),
                map=size,
                free=free,
            )
    s = eng.summary()
    return {"steps": eng.t, "delivered": s.tasks_delivered, "physical": s.physical_collisions}


def bench_engine(rec: Recorder, plan: Plan) -> dict[str, Any]:
    runs: dict[str, Any] = {}
    for seed in plan.seeds:  # seeds outside, sizes inside: drift does not follow size
        for n in plan.engine_n:
            runs[f"baseline/N{n}/{seed}"] = _run_baseline(
                rec, seed, plan.engine_size, n, plan.engine_steps
            )
            runs[f"supervised/N{n}/{seed}"] = _run_supervised(
                rec, seed, plan.engine_size, n, plan.engine_steps, "n"
            )
    for seed in plan.seeds:
        for side in plan.obs_sides:
            runs[f"obs/S{side}/{seed}"] = _run_supervised(
                rec, seed, side, 8 if side >= 16 else 2, plan.engine_steps, "map"
            )
    return runs


# --------------------------------------------------------------------------- analysis

#: Series → (row of ``04`` §9, size symbol, exponent of the bound in that symbol, note).
SERIES: dict[str, tuple[str, str, float, str]] = {
    "bfs_field": ("BFS distance field", "V", 1.0, "O(V)"),
    "conflict_detect_arbitrate": (
        "Conflict detection + arbitration",
        "N (K = N/2)",
        1.0,
        "O(N + K) expected",
    ),
    "supercover_traverse": ("Supercover check / segment cost", "l", 1.0, "O(l + 1)"),
    "segment_cost": ("Supercover check / segment cost", "l", 1.0, "O(l + 1)"),
    "path_monitor": (
        "Path monitor",
        "N",
        1.0,
        "N × O(H_r + H_v + min((2r_s+1)², K) + |Z| r_infl²), planner queries excluded",
    ),
    "baseline_controller": ("Baseline / reference follower / shield", "N", 1.0, "O(N)"),
    "reference_follower": ("Baseline / reference follower / shield", "N", 1.0, "O(N)"),
    "shield": ("Baseline / reference follower / shield", "N", 1.0, "O(N)"),
    "deadlock_resolver": ("Deadlock resolver", "N", 2.0, "O(N log N + N L) per step"),
    "endpoint_recovery": ("Endpoint recovery", "N", 2.0, "O(N² + K + N|J|) per step"),
    "supervisor": ("Execution Supervisor", "N", 2.0, "O(N² + …) per step"),
    "observation_build": (
        "Observation build",
        "N",
        2.0,
        "stated O(V + N r²); as implemented O(N² + N K + N r²) per step",
    ),
    "observation_build_by_V": (
        "Observation build",
        "W·H (N = 8)",
        1.0,
        "V-term; as implemented O(V) once per map version (cached)",
    ),
    "madql_update_batch": ("MADQL update", "B", 1.0, "O(B P)"),
    "madql_update_params": ("MADQL update", "P", 1.0, "O(B P)"),
    "ppo_update_samples": ("PPO iteration", "n = E N T_r", 1.0, "O(K E N T_r (P_π + P_V))"),
    "ppo_update_params": ("PPO iteration", "P_π + P_V", 1.0, "O(K E N T_r (P_π + P_V))"),
}


def fit(sizes: Sequence[float], medians: Sequence[float]) -> dict[str, float]:
    x, y = np.log(np.asarray(sizes)), np.log(np.asarray(medians))
    a = np.vstack([x, np.ones_like(x)]).T
    (slope, icpt), *_ = np.linalg.lstsq(a, y, rcond=None)
    pred = a @ np.array([slope, icpt])
    resid = y - pred
    n = len(x)
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - float((resid**2).sum()) / ss_tot if ss_tot > 0 else float("nan")
    se = math.sqrt(float((resid**2).sum()) / (n - 2) / float(((x - x.mean()) ** 2).sum()))
    half = T975.get(n - 2, 2.0) * se
    return {
        "exponent": float(slope),
        "ci_low": float(slope - half),
        "ci_high": float(slope + half),
        "r2": r2,
    }


def analyse(rows: list[dict[str, Any]], overhead: float) -> dict[str, Any]:
    by: dict[str, dict[float, list[float]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        by[r["series"]][r["size"]].append(r["seconds"])
    out: dict[str, Any] = {}
    for series, sizes in by.items():
        pts = []
        for size in sorted(sizes):
            a = np.asarray(sizes[size])
            pts.append(
                {
                    "size": size,
                    "n": int(a.size),
                    "median_s": float(np.median(a)),
                    "q25_s": float(np.percentile(a, 25)),
                    "q75_s": float(np.percentile(a, 75)),
                    "mean_s": float(a.mean()),
                    "max_s": float(a.max()),
                }
            )
        xs = [p["size"] for p in pts]
        meds = [p["median_s"] for p in pts]
        decades = math.log10(max(xs) / min(xs)) if min(xs) > 0 else 0.0
        reasons = []
        if len(pts) < 4:
            reasons.append(f"{len(pts)} sizes (< 4)")
        if decades < 1.0:
            reasons.append(f"range {decades:.2f} decades (< 1)")
        if min(meds) < 10 * overhead:
            reasons.append("a median below 10× the timer overhead")
        if min(meds) <= 0:
            reasons.append("a zero median")
        entry: dict[str, Any] = {"points": pts, "decades": decades}
        if len(pts) >= 2 and pts[-1]["median_s"] > 0 and pts[-2]["median_s"] > 0:
            # descriptive only: the slope between the two largest sizes
            entry["local_slope_top"] = math.log(pts[-1]["median_s"] / pts[-2]["median_s"]) / (
                math.log(pts[-1]["size"] / pts[-2]["size"])
            )
        if reasons:
            entry["fit"] = None
            entry["no_fit_reason"] = "; ".join(reasons)
        else:
            entry["fit"] = fit(xs, meds)
        if series in SERIES:
            row, sym, bound_exp, bound = SERIES[series]
            entry.update(row=row, size_symbol=sym, bound=bound, bound_exponent=bound_exp)
        out[series] = entry
    return out


def tables_markdown(res: dict[str, Any]) -> str:
    lines = [
        "# AC-8 complexity-scaling measurements",
        "",
        f"Run {res['started']} – {res['finished']}; {res['environment'].get('platform', '')}; "
        f"power at start {res['power_start']}, at end {res['power_end']}.",
        f"Timer: overhead median {res['timer']['overhead_median_s'] * 1e9:.0f} ns, "
        f"p99 {res['timer']['overhead_p99_s'] * 1e9:.0f} ns, "
        f"stated resolution {res['timer']['resolution_s'] * 1e9:.0f} ns.",
        "",
        "| Series | Row (`04` §9) | Size | Bound | Sizes (median ms) | Fitted exponent "
        "[95 % CI], R² | Slope between the two largest sizes |",
        "|---|---|---|---|---|---|---|",
    ]
    for series, e in res["analysis"].items():
        pts = ", ".join(f"{p['size']:g}: {p['median_s'] * 1e3:.4g}" for p in e["points"])
        if e["fit"]:
            f = e["fit"]
            fit_s = f"{f['exponent']:.2f} [{f['ci_low']:.2f}, {f['ci_high']:.2f}], {f['r2']:.3f}"
        else:
            fit_s = f"no fit ({e['no_fit_reason']})"
        top = e.get("local_slope_top")
        top_s = "" if top is None else f"{top:.2f}"
        lines.append(
            f"| `{series}` | {e.get('row', '')} | {e.get('size_symbol', '')} | "
            f"{e.get('bound', '')} | {pts} | {fit_s} | {top_s} |"
        )
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- driver


def _torch_version() -> str | None:
    try:
        import torch
    except ImportError:
        return None
    return str(torch.__version__)


def run(plan: Plan) -> tuple[dict[str, Any], Recorder]:
    rec = Recorder()
    res: dict[str, Any] = {
        "started": time.strftime("%Y-%m-%d %H:%M:%S"),
        "environment": {
            **environment_info(),
            "platform": platform.platform(),
            "torch": _torch_version(),
        },
        "power_start": power_state(),
        "plan": {k: v for k, v in plan.__dict__.items()},
        "timer": timer_overhead(),
    }
    phases: dict[str, float] = {}
    for name, fn in (
        ("bfs", bench_bfs),
        ("conflicts", bench_conflicts),
        ("segments", bench_segments),
    ):
        t0 = time.perf_counter()
        fn(rec, plan)
        phases[name] = time.perf_counter() - t0
    t0 = time.perf_counter()
    res["madql"] = bench_madql(rec, plan)
    phases["madql"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    res["ppo"] = bench_ppo(rec, plan)
    phases["ppo"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    res["engine_runs"] = bench_engine(rec, plan)
    phases["engine"] = time.perf_counter() - t0
    res["phase_seconds"] = phases
    res["power_end"] = power_state()
    res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    # the clock is quantised: the empty-region median can read 0, so the noise floor used by
    # the fit rule is the larger of that median and the stated resolution
    floor = max(res["timer"]["overhead_median_s"], res["timer"]["resolution_s"])
    res["analysis"] = analyse(rec.rows, floor)
    return res, rec


def write(res: dict[str, Any], rec: Recorder, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    keys = sorted({k for r in rec.rows for k in r})
    with (out / "samples.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rec.rows)
    (out / "summary.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    (out / "tables.md").write_text(tables_markdown(res), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--quick", action="store_true", help="tiny sizes (smoke test)")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args(argv)
    if args.out.exists() and any(args.out.iterdir()) and not args.overwrite:
        print(f"{args.out} exists; use --overwrite to replace it", file=sys.stderr)
        return 2
    res, rec = run(Plan.quick() if args.quick else Plan())
    write(res, rec, args.out)
    print(tables_markdown(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
