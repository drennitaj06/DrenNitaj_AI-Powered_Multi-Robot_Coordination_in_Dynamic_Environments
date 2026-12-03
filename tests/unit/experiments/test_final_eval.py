"""Final-evaluation runner: guards, fidelity to the frozen run_episode, caps, resumption and
the automated seed-range overlap checks (protocol §6, A6)."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest

from robocoord.experiments import final_eval as fe
from robocoord.marl import evaluation, scenarios
from robocoord.marl.evaluation import EvalTask
from robocoord.marl.scenarios import ScenarioDist

TIMING = {"wall_s", "prepare_s", "act_s"}
SMALL = ScenarioDist("e6-test-cell", "static", (2,), (16,), (0.15,), (0,), 60)
CONFIGS = Path(__file__).resolve().parents[3] / "configs" / "experiments"


def _strip(rec: dict[str, object]) -> dict[str, object]:
    return {k: v for k, v in rec.items() if k not in TIMING}


# ------------------------------------------------------------------ seed ranges (A6)
def test_seed_registry_is_pairwise_disjoint() -> None:
    assert fe.overlaps(fe.SEED_REGISTRY) == []


def test_overlap_detector_detects_overlap() -> None:
    assert fe.overlaps({"a": range(0, 10), "b": range(9, 12), "c": range(12, 13)}) == [("a", "b")]


def test_final_blocks_are_the_approved_ranges_inside_the_test_range() -> None:
    assert {
        "E5": range(20_500, 20_550),
        "E6": range(20_400, 20_420),
        "E7": range(20_300, 20_350),
    } == fe.TEST_BLOCKS
    for name, r in fe.TEST_BLOCKS.items():
        assert fe.SEED_REGISTRY[name] == r
        assert scenarios.RESERVED_TEST.start <= r.start and r.stop <= scenarios.RESERVED_TEST.stop
    # E5 must not reuse the Issue #4 comparison seeds (protocol §6.1)
    assert not set(fe.TEST_BLOCKS["E5"]) & set(fe.SEED_REGISTRY["issue4-comparison"])


def _config_seeds() -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    for path in sorted(CONFIGS.glob("*.toml")):
        data = tomllib.loads(path.read_text("utf-8"))
        seeds = [int(data.get("experiment", {}).get("seed_base", 30_000))]
        seeds += [int(s) for s in data.get("factors", {}).get("seed", [])]
        out[path.name] = seeds
    return out


def test_no_experiment_config_uses_a_final_evaluation_seed() -> None:
    final = set().union(*(set(r) for r in fe.TEST_BLOCKS.values()))
    seeds = _config_seeds()
    assert seeds, "no experiment configs found"
    clash = {name: sorted(set(s) & final) for name, s in seeds.items() if set(s) & final}
    assert clash == {}


def test_every_config_seed_is_in_a_documented_range() -> None:
    undocumented = {
        name: [s for s in seeds if not any(s in r for r in fe.SEED_REGISTRY.values())]
        for name, seeds in _config_seeds().items()
    }
    assert {k: v for k, v in undocumented.items() if v} == {}


# ------------------------------------------------------------------ guards and runner
def test_guard_accepts_only_reserved_test_ranges() -> None:
    with fe.installed():
        assert evaluation.check_seeds([20_500, 20_549], "E5") == [20_500, 20_549]
        assert evaluation.check_seeds([20_300], "E7") == [20_300]
        with pytest.raises(scenarios.SeedBlockError):
            evaluation.check_seeds([20_200], "E5")  # the Issue #4 seeds are not E5 seeds
        with pytest.raises(scenarios.SeedBlockError):
            evaluation.check_seeds([20_500], "B")  # never a test seed under a validation name
        assert evaluation.check_seeds([10_020], "B") == [10_020]
    assert evaluation.check_seeds is fe._ORIGINAL_CHECK
    assert evaluation.LEVELS is scenarios.LEVELS


def test_runner_reproduces_frozen_run_episode_on_validation_seed() -> None:
    task = EvalTask("baseline", "obstacles", 10_020, block="B")
    direct = evaluation.run_episode(task)
    with fe.installed():
        via = fe.run_one(task)
    assert via["status"] == "ok"
    for k, v in _strip(direct).items():
        assert via[k] == v, k


def test_extra_scenario_registry_and_no_mutation_of_levels() -> None:
    before = dict(scenarios.LEVELS)
    with fe.installed({"e6:test": SMALL}):
        rec = fe.run_one(EvalTask("baseline", "e6:test", 20_400, block="E6"))
    assert rec["status"] == "ok" and rec["robots"] == 2
    assert dict(scenarios.LEVELS) == before
    with pytest.raises(ValueError):
        fe.install({"full": SMALL})


def test_cap_records_timeout_and_errors_are_recorded() -> None:
    with fe.installed({"e6:test": SMALL}):
        rec = fe.run_one(EvalTask("baseline", "e6:test", 20_401, block="E6"), cap_s=0.0)
        bad = fe.run_one(EvalTask("baseline", "e6:test", 20_420, block="E6"))
    assert rec["status"] == "timeout"
    assert bad["status"] == "error" and "SeedBlockError" in bad["detail"]


def test_run_appends_and_resumes(tmp_path: Path) -> None:
    out = tmp_path / "records.jsonl"
    tasks = [EvalTask("baseline", "e6:test", s, block="E6") for s in (20_400, 20_401)]
    c1 = fe.run(tasks, out, extra={"e6:test": SMALL})
    assert c1 == {"skipped_existing": 0, "ok": 2}
    c2 = fe.run(tasks, out, extra={"e6:test": SMALL})
    assert c2 == {"skipped_existing": 2}
    lines = out.read_text("utf-8").splitlines()
    assert len(lines) == 2 and all(json.loads(x)["status"] == "ok" for x in lines)
