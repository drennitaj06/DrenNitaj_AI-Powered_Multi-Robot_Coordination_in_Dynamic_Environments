"""Shared episode runner for the final evaluation on test seeds (E5, E6, E7; Issues #7 and #8).

The Issue 6A protocols hash ``marl/evaluation.py``, ``marl/scenarios.py``, ``sim/engine.py`` and
other modules (``tools/selection/block_c.py``, ``block_d.py``, ``tools/phase3/phase3.py``), so
this runner must not change them. It calls the **unmodified** :func:`robocoord.marl.evaluation.
run_episode` and installs, per process, two guards (the pattern of ``tools/phase6/phase6.py``):

* **Seed guard.** ``run_episode`` accepts only blocks ``train``/``A``/``B``. The guard additionally
  accepts the reserved test ranges of :data:`TEST_BLOCKS` for an ``EvalTask.block`` named after
  the experiment, and nothing else (``docs/research/2026-11-30-issue-7-8-evaluation-protocol.md``
  §6). Test seeds are never accepted under a validation block name.
* **Scenario registry.** ``run_episode`` samples ``LEVELS[task.level]``. Extra distributions
  (E6 cells, E7 data families: any object with ``sample(seed) -> ScenarioSpec``) are made
  visible to it by rebinding ``evaluation.LEVELS`` to a *new* mapping that contains the original
  levels plus the extras. ``marl.scenarios.LEVELS`` itself is never mutated.

A per-episode wall-clock cap is enforced through ``run_episode``'s read-only observer hook (the
observer raises between steps); a capped episode is recorded with ``status = "timeout"``, an
exception with ``status = "error"`` — never dropped (``05`` §B.1). Records are appended to a
JSONL file; a re-run skips tasks whose key is already present (resumable).
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Iterable, Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import contextmanager
from dataclasses import asdict, fields, is_dataclass
from pathlib import Path
from typing import Any, Protocol

from robocoord.marl import evaluation
from robocoord.marl.evaluation import EvalTask
from robocoord.marl.scenarios import LEVELS, SeedBlockError, check_seeds
from robocoord.scenario.spec import ScenarioSpec

#: Test-seed ranges of the final evaluation (protocol §6, approved 2026-11-30: A6). E5 uses the
#: fresh range 20 500–20 549, not 20 200–20 249, whose failures shaped endpoint recovery.
TEST_BLOCKS: dict[str, range] = {
    "E5": range(20_500, 20_550),
    "E6": range(20_400, 20_420),
    "E7": range(20_300, 20_350),
}

#: Every documented seed range of the project (protocol §6.3). The tests check that these are
#: pairwise disjoint, that TEST_BLOCKS is exactly the final-evaluation subset, and that no
#: experiment config uses a seed inside a final-evaluation block.
SEED_REGISTRY: dict[str, range] = {
    "training": range(0, 10_000),
    "validation-A": range(10_000, 10_020),
    "validation-B": range(10_020, 10_100),
    "6A-block-C": range(11_000, 11_120),
    "6A-block-D": range(12_000, 12_200),
    "6A-block-S": range(13_000, 13_080),
    "6A-block-V": range(14_000, 14_200),
    "E2": range(20_000, 20_020),
    "E3b": range(20_100, 20_130),
    "issue4-comparison": range(20_200, 20_250),
    "E7": TEST_BLOCKS["E7"],
    "E6": TEST_BLOCKS["E6"],
    "E5": TEST_BLOCKS["E5"],
    # Micro-benchmarks use ``seed_base`` as the first element of a tuple RNG key
    # (``planning_runs.make_map``, ``allocation_runs.e3a_matrix``), so one value each;
    # E1b's two configs share 31 000 on purpose (same queries). perf uses ten scenario seeds.
    "E1a": range(30_000, 30_001),
    "E3a": range(30_400, 30_401),
    "perf": range(30_500, 30_510),
    "E1b": range(31_000, 31_001),
    "E1c": range(32_000, 32_001),
    "E1-maze": range(33_000, 33_001),
    "test-fixture": range(39_900, 39_901),
}


def overlaps(registry: Mapping[str, range]) -> list[tuple[str, str]]:
    """Pairs of registry entries whose ranges intersect (empty list: all disjoint)."""
    items = sorted(registry.items(), key=lambda kv: kv[1].start)
    out = []
    for i, (a, ra) in enumerate(items):
        for b, rb in items[i + 1 :]:
            if max(ra.start, rb.start) < min(ra.stop, rb.stop):
                out.append((a, b))
    return out


class ScenarioSource(Protocol):
    def sample(self, seed: int) -> ScenarioSpec: ...


class EpisodeTimeoutError(RuntimeError):
    """Raised between steps when an episode exceeds its wall-clock cap."""


class _Cap:
    """Read-only observer that aborts an episode after ``cap_s`` seconds of wall time."""

    def __init__(self, cap_s: float | None) -> None:
        self.cap_s = cap_s
        self.t0 = time.perf_counter()

    def before(self, engine: Any, view: Any, actions: Any) -> None:
        if self.cap_s is not None and time.perf_counter() - self.t0 > self.cap_s:
            raise EpisodeTimeoutError(f"wall-clock cap {self.cap_s} s exceeded at t={engine.t}")

    def after(self, engine: Any, outcome: Any) -> None:
        return None


_ORIGINAL_CHECK = check_seeds
_ORIGINAL_LEVELS = LEVELS


def guarded_check_seeds(seeds: Iterable[int], block: str) -> list[int]:
    """``check_seeds`` extended by the reserved test blocks (and only those)."""
    if block in TEST_BLOCKS:
        allowed = TEST_BLOCKS[block]
        out = [int(s) for s in seeds]
        bad = [s for s in out if s not in allowed]
        if bad:
            raise SeedBlockError(
                f"seeds {bad[:5]} are outside test block {block} "
                f"({allowed.start}–{allowed.stop - 1})"
            )
        return out
    return _ORIGINAL_CHECK(seeds, block)


def install(extra: Mapping[str, ScenarioSource] | None = None) -> None:
    """Install both guards in this process (idempotent)."""
    clash = set(extra or {}) & set(_ORIGINAL_LEVELS)
    if clash:
        raise ValueError(f"extra scenario keys shadow the original levels: {sorted(clash)}")
    setattr(evaluation, "check_seeds", guarded_check_seeds)  # noqa: B010 (module global)
    setattr(evaluation, "LEVELS", {**_ORIGINAL_LEVELS, **(extra or {})})  # noqa: B010


def uninstall() -> None:
    setattr(evaluation, "check_seeds", _ORIGINAL_CHECK)  # noqa: B010
    setattr(evaluation, "LEVELS", _ORIGINAL_LEVELS)  # noqa: B010


@contextmanager
def installed(extra: Mapping[str, ScenarioSource] | None = None) -> Iterator[None]:
    install(extra)
    try:
        yield
    finally:
        uninstall()


# ------------------------------------------------------------------ instance identity
def _canon(obj: Any) -> Any:
    if is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: _canon(getattr(obj, f.name)) for f in fields(obj)}
    if hasattr(obj, "to_rows"):  # OccupancyGrid
        return {"rows": obj.to_rows()}
    if isinstance(obj, tuple | list):
        return [_canon(x) for x in obj]
    if hasattr(obj, "value") and not isinstance(obj, int | float | str | bool):
        return obj.value  # enums (Action)
    return obj


def spec_sha256(spec: ScenarioSpec) -> str:
    """SHA-256 of a canonical serialisation of every field of the scenario: map, robots,
    obstacles, scheduled tasks with release times, arrivals, map events, horizon, seed."""
    text = json.dumps(_canon(spec), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


def task_key(task: EvalTask) -> str:
    """Identity of a task in a record file (every field that defines the episode)."""
    return json.dumps(asdict(task), sort_keys=True)


def run_one(task: EvalTask, cap_s: float | None = None) -> dict[str, Any]:
    """One episode with the guards already installed; never raises for episode failures."""
    base = {"key": task_key(task), "label": task.label, "level": task.level, "seed": task.seed}
    t0 = time.perf_counter()
    try:
        rec = evaluation.run_episode(task, observer=_Cap(cap_s))
    except EpisodeTimeoutError as exc:
        return {**base, "status": "timeout", "detail": str(exc),
                "wall_s": time.perf_counter() - t0}  # fmt: skip
    except Exception as exc:
        return {**base, "status": "error", "detail": f"{type(exc).__name__}: {exc}",
                "wall_s": time.perf_counter() - t0}  # fmt: skip
    levels = getattr(evaluation, "LEVELS")  # noqa: B009 (rebound by install())
    instance = spec_sha256(levels[task.level].sample(task.seed))
    return {**rec, **base, "status": "ok", "supervisor_mode": task.supervisor,
            "instance_sha256": instance}  # fmt: skip


def _worker_init(extra: Mapping[str, ScenarioSource] | None) -> None:
    install(extra)


def _worker(task: EvalTask, cap_s: float | None) -> dict[str, Any]:
    return run_one(task, cap_s)


def done_keys(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    out = set()
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                out.add(json.loads(line)["key"])
    return out


def run(
    tasks: Sequence[EvalTask],
    out: Path,
    *,
    workers: int = 1,
    cap_s: float | None = None,
    extra: Mapping[str, ScenarioSource] | None = None,
) -> dict[str, int]:
    """Run every task not yet recorded in ``out`` (JSONL, append-only). Returns status counts."""
    out.parent.mkdir(parents=True, exist_ok=True)
    seen = done_keys(out)
    todo = [t for t in tasks if task_key(t) not in seen]
    keys = [task_key(t) for t in todo]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate tasks in the task list")
    counts: dict[str, int] = {"skipped_existing": len(tasks) - len(todo)}
    with out.open("a", encoding="utf-8") as f:
        if workers <= 1:
            with installed(extra):
                for t in todo:
                    rec = run_one(t, cap_s)
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
                    counts[rec["status"]] = counts.get(rec["status"], 0) + 1
        else:
            with ProcessPoolExecutor(workers, initializer=_worker_init, initargs=(extra,)) as ex:
                futs = [ex.submit(_worker, t, cap_s) for t in todo]
                for fut in as_completed(futs):
                    rec = fut.result()
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
                    counts[rec["status"]] = counts.get(rec["status"], 0) + 1
    return counts


def pairing_errors(records: Iterable[Mapping[str, Any]]) -> list[str]:
    """Instances (level, seed) whose ``ok`` records carry different ``instance_sha256`` values:
    paired arms must have run on byte-identical scenarios (protocol §8.5). Empty: all paired."""
    seen: dict[tuple[str, int], set[str]] = {}
    for r in records:
        if r.get("status") == "ok":
            seen.setdefault((str(r["level"]), int(r["seed"])), set()).add(str(r["instance_sha256"]))
    return [f"{lv}/{s}: {sorted(h)}" for (lv, s), h in sorted(seen.items()) if len(h) > 1]


CAMPAIGN_FLAG = "--authorized-campaign"
#: Per-episode wall-clock cap of E5: the ``timeout_s = 900`` of ``configs/experiments/e5_*.toml``
#: (the Issue #4 E5 slice). A capped episode is recorded as ``timeout``, never dropped.
E5_CAP_S = 900.0
E6_CAP_S = 600.0  # 05 §B.4: "cap 10 min/episode"


def longest_first(tasks: Sequence[EvalTask]) -> list[EvalTask]:
    """Scheduling only (no effect on any episode): RRT* episodes first, so the slowest work
    does not form the tail of the run. Stable within each planner."""
    return sorted(tasks, key=lambda t: t.planner != "rrtstar")


def smoke_report(out: Path) -> dict[str, Any]:
    recs = [json.loads(x) for x in out.read_text("utf-8").splitlines() if x.strip()]
    status: dict[str, int] = {}
    for r in recs:
        status[r["status"]] = status.get(r["status"], 0) + 1
    learned = [
        r for r in recs if r.get("status") == "ok" and r.get("controller") in ("madql", "ppo")
    ]
    return {
        "records": len(recs),
        "status": status,
        "not_ok": [(r["label"], r["level"], r.get("detail")) for r in recs if r["status"] != "ok"],
        "pairing_errors": pairing_errors(recs),
        "learned_with_checkpoint": sum(1 for r in learned if r.get("checkpoint")),
        "learned_ok": len(learned),
        "physical_collisions": sum(int(r.get("physical_collisions") or 0) for r in recs),
        "distinct_instances": len({(r["level"], r["seed"]) for r in recs}),
        "max_wall_s": max((float(r.get("wall_s") or 0) for r in recs), default=0.0),
    }


def e7_smoke(out: Path, seeds: Sequence[int], workers: int = 10) -> dict[str, Any]:
    """E7 smoke on validation-block-B seeds (never test seeds): the full design (3 families ×
    6 arms) on ``seeds``, a resume pass, a cap check, an error check, and the E7 checks:
    manifest, pairing across arms, scenario reproducibility, maze pool and NYC cap guard."""
    from collections import Counter, defaultdict

    from robocoord.experiments import e7

    if any(s not in SEED_REGISTRY["validation-B"] for s in seeds):
        raise SystemExit("E7 smoke seeds must lie in validation block B (10 020-10 099)")
    tasks = e7.e7_tasks(seeds=seeds, block="B")
    manifest_check = e7.validate_manifest(tasks, seeds)
    sources = e7.e7_sources()
    out.mkdir(parents=True, exist_ok=True)
    rec = out / "records.jsonl"
    first = run(tasks, rec, workers=workers, cap_s=e7.E7_CAP_S, extra=sources)
    again = run(tasks, rec, workers=workers, cap_s=e7.E7_CAP_S, extra=sources)  # skips all
    cap = run(tasks[:1], out / "cap_check.jsonl", cap_s=0.0, extra=sources)  # must record
    from dataclasses import replace as _replace

    learned = next(t for t in tasks if t.checkpoint)  # a task that loads a checkpoint
    bad = _replace(learned, checkpoint="results/training/does-not-exist/best.pt")
    err = run([bad], out / "error_check.jsonl", cap_s=e7.E7_CAP_S, extra=sources)
    recs = [json.loads(x) for x in rec.read_text("utf-8").splitlines() if x.strip()]
    # reproducibility and pairing: every arm of (family, seed) carries the instance hash of a
    # fresh, independent regeneration
    regen = {(f, s): spec_sha256(e7.e7_sources()[f].sample(s)) for f in e7.FAMILIES for s in seeds}
    hashes: dict[tuple[str, int], set[str]] = defaultdict(set)
    for r in recs:
        if r.get("status") == "ok":
            hashes[(r["level"], r["seed"])].add(r["instance_sha256"])
    per_cell = defaultdict(list)
    for r in recs:
        if r.get("status") == "ok":
            t = json.loads(r["key"])
            per_cell[(r["level"], e7.arm_of(t))].append(r)
    maze = sources[e7.MAZE]
    nyc_src = sources[e7.NYC]
    report = {
        "seeds": list(seeds), "configurations": len(tasks), "manifest_check": manifest_check,
        "first_pass": first, "resume_pass": again, "cap_check": cap, "error_check": err,
        "error_detail": [json.loads(x).get("detail") for x in
                         (out / "error_check.jsonl").read_text("utf-8").splitlines()],
        **smoke_report(rec),
        "arms_per_instance": sorted({len({e7.arm_of(json.loads(r["key"])) for r in recs
                                          if (r["level"], r["seed"]) == k}) for k in hashes}),
        "instances_with_one_hash": sum(len(v) == 1 for v in hashes.values()),
        "instances": len(hashes),
        "hash_equals_fresh_regeneration": all(hashes[k] == {regen[k]} for k in hashes),
        "maze_pool": list(maze.pool), "maze_index": {s: maze.maze_index(s) for s in seeds},
        "nyc_cap": {"max_lambda": nyc_src.cap.max_lambda,
                    "capped_hours": list(nyc_src.cap.capped_hours)},
        "record_fields": sorted(recs[0]) if recs else [],
        "status_by_family": {f: dict(Counter(r["status"] for r in recs if r["level"] == f))
                             for f in e7.FAMILIES},
        "per_cell": {f"{k[0]}|{k[1]}": {
            "episodes": len(v), "completion": sum(r["delivered"] for r in v)
            / max(1, sum(r["released"] for r in v)),
            "terminated": sum(bool(r["terminated"]) for r in v),
            "conflicts_mean": sum(r["conflicts_total"] for r in v) / len(v),
            "collisions": sum(r["physical_collisions"] for r in v),
            "wall_s_max": max(r["wall_s"] for r in v)} for k, v in sorted(per_cell.items())},
    }  # fmt: skip
    (out / "smoke_report.json").write_text(json.dumps(report, indent=1, default=str), "utf-8")
    return report


def main(argv: Sequence[str] | None = None) -> int:
    """``plan`` prints the task counts (no episode is run). ``smoke`` runs one episode per E5
    arm configuration on a validation-block-B seed (never a test seed) and checks the gates.
    ``run`` executes one experiment and refuses without ``--authorized-campaign``."""
    import argparse

    from robocoord.experiments import final_tasks as ft

    ap = argparse.ArgumentParser(prog="python -m robocoord.experiments.final_eval")
    sub = ap.add_subparsers(dest="action", required=True)
    sub.add_parser("plan", help="print the task counts of E5 and E6")
    sm = sub.add_parser("smoke", help="E5 or E6 smoke test on validation block B")
    sm.add_argument("--experiment", choices=["E5", "E6", "E7"], default="E5")
    sm.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=None,
        help="E7 smoke: validation-block-B seeds (default 10020 10021)",
    )
    sm.add_argument("--out", type=Path, required=True)
    sm.add_argument("--workers", type=int, default=10)
    sm.add_argument("--seed", type=int, default=10_020)
    r = sub.add_parser("run", help="run one experiment (needs the authorization flag)")
    r.add_argument("experiment", choices=["E5", "E6", "E7"])
    r.add_argument("--out", type=Path, required=True)
    r.add_argument("--workers", type=int, default=10)
    r.add_argument(CAMPAIGN_FLAG, action="store_true", dest="authorized")
    a = ap.parse_args(argv)
    if a.action == "plan":
        print(json.dumps(ft.summary(), indent=1))
        return 0
    if a.action == "smoke" and a.experiment == "E7":
        from robocoord.experiments import e7

        report = e7_smoke(a.out, a.seeds or [10_020, 10_021], a.workers)
        print(json.dumps({k: v for k, v in report.items() if k != "per_cell"}, indent=1))
        return 0
    if a.action == "smoke":
        e6 = a.experiment == "E6"
        tasks = ft.e6_smoke_tasks(a.seed) if e6 else ft.e5_smoke_tasks(a.seed)
        cap_s, extra = (E6_CAP_S, ft.e6_dists()) if e6 else (E5_CAP_S, None)
        rec = a.out / "records.jsonl"
        first = run(longest_first(tasks), rec, workers=a.workers, cap_s=cap_s, extra=extra)
        again = run(tasks, rec, workers=a.workers, cap_s=cap_s, extra=extra)  # skips all
        cap = run(tasks[:1], a.out / "cap_check.jsonl", cap_s=0.0, extra=extra)  # must record
        report = {"configurations": len(tasks), "first_pass": first, "resume_pass": again,
                  "cap_check": cap, **smoke_report(rec)}  # fmt: skip
        (a.out / "smoke_report.json").write_text(json.dumps(report, indent=1), "utf-8")
        print(json.dumps(report, indent=1))
        return 0
    if not a.authorized:
        raise SystemExit(f"refused: the final campaign needs {CAMPAIGN_FLAG} (student approval)")
    if a.experiment == "E7":
        from robocoord.experiments import e7

        tasks7 = e7.e7_tasks()
        check = e7.validate_manifest(tasks7)
        if not check["ok"]:
            raise SystemExit(f"E7 task list invalid: {check}")
        counts = run(tasks7, a.out / "records.jsonl", workers=a.workers, cap_s=e7.E7_CAP_S,
                     extra=e7.e7_sources())  # fmt: skip
        print(json.dumps(counts))
        return 0
    if a.experiment == "E5":
        tasks = [t for arm in ft.e5_tasks().values() for t in arm]
        counts = run(longest_first(tasks), a.out / "records.jsonl", workers=a.workers,
                     cap_s=E5_CAP_S)  # fmt: skip
    else:
        counts = run(longest_first(ft.e6_tasks()), a.out / "records.jsonl", workers=a.workers,
                     cap_s=E6_CAP_S, extra=ft.e6_dists())  # fmt: skip
    print(json.dumps(counts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
