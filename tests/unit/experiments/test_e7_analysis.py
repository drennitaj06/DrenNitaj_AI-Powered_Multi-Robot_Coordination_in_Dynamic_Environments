"""E7 analysis (``robocoord.experiments.e7_analysis``): seed-level aggregation, pairing by seed,
the Wilcoxon / Holm conventions, ties and zero differences, missing and duplicate records, and
reproducible tables. Synthetic records throughout; one test checks the real (git-ignored)
campaign records when present and is skipped otherwise."""

from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy.stats import PermutationMethod, wilcoxon  # type: ignore[import-untyped]

from robocoord.experiments import e7_analysis as ea
from robocoord.experiments.e7 import ARMS, FAMILIES
from robocoord.experiments.stats import holm, wilcoxon_p

ROOT = Path(__file__).resolve().parents[3]
REAL = ROOT / ea.RECORDS


def _rec(family: str, arm: str, seed: int, **kw: Any) -> dict[str, Any]:
    a = next(x for x in ARMS if x.name == arm)
    key = {"controller": a.controller, "level": family, "seed": seed, "label": a.label,
           "supervisor": "R+S" if a.rsd else "off", "deadlock": a.rsd, "block": "E7"}  # fmt: skip
    conflicts = kw.pop("conflicts", {"RRv": 0, "RRs": 0, "ROv": 0, "ROs": 0, "INV": 0})
    r = {"status": "ok", "level": family, "seed": seed, "key": json.dumps(key, sort_keys=True),
         "released": 20, "delivered": 20, "completion": 1.0, "terminated": True, "steps": 200,
         "mean_flow_time": 30.0, "conflicts": conflicts,
         "conflicts_total": sum(conflicts.values()), "conflicts_per_100": 0.0,
         "physical_collisions": 0, "wait_ratio": 0.0, "planner_calls": 10,
         "deviation_rate_per_100": 0.0, "wall_s": 0.1, "robots": 8}  # fmt: skip
    r.update(kw)
    return r


def _design(fn: Any = None) -> list[dict[str, Any]]:
    """Full 3 × 6 × 50 design; ``fn(family, arm, seed)`` returns field overrides."""
    out = []
    for f in FAMILIES:
        for a in ARMS:
            for s in ea.SEEDS:
                out.append(_rec(f, a.name, s, **((fn or (lambda *_: {}))(f, a.name, s))))
    return out


# ------------------------------------------------------------------ loading / integrity
def test_index_refuses_duplicates() -> None:
    recs = _design()
    with pytest.raises(ValueError, match="duplicate"):
        ea.index([*recs, dict(recs[7])])


def test_index_reports_missing_and_failed_records() -> None:
    recs = _design()
    dropped = recs.pop(3)
    recs[10] = {**recs[10], "status": "error"}
    _, info = ea.index(recs)
    assert info["missing"] == [(dropped["level"], "reference", dropped["seed"])]
    assert len(info["not_ok"]) == 1 and info["status"] == {"ok": 898, "error": 1}


def test_missing_and_none_values_are_excluded_and_counted() -> None:
    recs = _design(lambda f, a, s: {"mean_flow_time": None} if s % 10 == 0 else {})
    recs = [r for r in recs if not (r["seed"] == 20_301 and r["level"] == "e7-nyc")]
    idx, _ = ea.index(recs)
    x, _, excl = ea._pairs(idx, "e7-synthetic", "baseline", "reference",
                           "flow_time_delivered_only")  # fmt: skip
    assert (len(x), excl) == (45, 5)
    x, _, excl = ea._pairs(idx, "e7-nyc", "baseline", "reference", "completion")
    assert (len(x), excl) == (49, 1)
    errored = [{**r, "status": "error"} if r["seed"] == 20_302 else r for r in recs]
    idx, _ = ea.index(errored)
    assert ea._pairs(idx, "e7-maze", "baseline", "reference", "completion")[2] == 1


# ------------------------------------------------------------------ pairing and aggregation
def test_pairing_is_by_seed_not_by_record_order() -> None:
    rng = np.random.default_rng(3)
    vals = {s: float(rng.random()) for s in ea.SEEDS}
    recs = _design(lambda f, a, s: {"completion": vals[s] + (0.1 if a == "baseline" else 0.0)})
    shuffled = list(recs)
    random.Random(1).shuffle(shuffled)
    for rs in (recs, shuffled):
        idx, _ = ea.index(rs)
        x, y, _ = ea._pairs(idx, "e7-maze", "baseline", "reference", "completion")
        d = np.subtract(x, y)
        assert np.allclose(d, 0.1)  # each seed paired with itself: constant difference
        res = ea.paired_test(x, y, n_boot=500)
        assert res["mean_diff"] == pytest.approx(0.1) and res["low"] == pytest.approx(0.1)
        assert res["r"] == 1.0


def test_descriptive_aggregates_per_seed_and_pooled() -> None:
    def fn(f: str, a: str, s: int) -> dict[str, Any]:
        if a == "baseline" and f == "e7-maze":
            full = s < 20_310
            return {"delivered": 20 if full else 10, "released": 20,
                    "completion": 1.0 if full else 0.5, "terminated": full,
                    "steps": 200 if full else 400}  # fmt: skip
        return {}

    idx, _ = ea.index(_design(fn))
    row = next(r for r in ea.descriptive(idx) if r["family"] == "e7-maze"
               and r["arm"] == "baseline")  # fmt: skip
    assert row["seeds"] == 50 and row["completion_mean"] == pytest.approx((10 + 40 * 0.5) / 50)
    assert row["tasks_delivered"] == 10 * 20 + 40 * 10 and row["tasks_released"] == 1000
    assert row["completion_pooled"] == pytest.approx(600 / 1000)
    assert row["episodes_all_tasks_delivered"] == 10 and row["episodes_at_step_limit"] == 40


# ------------------------------------------------------------------ Wilcoxon, ties, zeros
def test_all_zero_differences_give_p_one_and_no_statistic() -> None:
    res = ea.paired_test([1.0] * 50, [1.0] * 50, n_boot=200)
    assert res["p"] == 1.0 and res["wilcoxon_W"] is None and res["n_nonzero"] == 0
    assert res["zero_differences"] == 50 and res["p_exact"] == 1.0 and res["r"] == 0.0
    assert res["wilcoxon_method"] == "none"


def test_zero_differences_are_dropped_and_reported() -> None:
    x = [1.0] * 44 + [2.0, 3.0, 4.0, 5.0, 6.0, 0.0]
    y = [1.0] * 50
    res = ea.paired_test(x, y, n_boot=200)
    assert (res["n_nonzero"], res["zero_differences"]) == (6, 44)
    assert res["p"] == wilcoxon_p(x, y)  # the project convention, unchanged
    assert res["wilcoxon_method"] == "asymptotic"  # SciPy's choice with zeros and n > 13
    assert res["p_exact"] == pytest.approx(wilcoxon([1, 2, 3, 4, 5, -1], method="exact").pvalue)


def test_exact_p_matches_scipy_without_ties_and_permutation_with_ties() -> None:
    rng = np.random.default_rng(0)
    for n in (4, 9, 20, 40):
        d = rng.normal(0.2, 1.0, n)
        assert ea.signed_rank_exact_p(d) == pytest.approx(wilcoxon(d, method="exact").pvalue)
    for n in (7, 11, 13):
        d = rng.integers(-3, 4, 3 * n).astype(float)
        d = d[d != 0][:n]
        perm = wilcoxon(d, method=PermutationMethod()).pvalue
        assert ea.signed_rank_exact_p(d) == pytest.approx(perm)
    assert ea.signed_rank_exact_p([1.0] * 5) == pytest.approx(2 / 32)
    assert ea.signed_rank_exact_p([1.0] * 6) == pytest.approx(2 / 64)


def test_wilcoxon_method_follows_scipy_auto_rule() -> None:
    assert ea.wilcoxon_method([1.0, 2.0, 3.0]) == "exact"
    assert ea.wilcoxon_method([1.0, 1.0, 3.0]) == "permutation"
    assert ea.wilcoxon_method([1.0, 2.0, 0.0]) == "permutation"
    assert ea.wilcoxon_method([*range(1, 30), 0.0]) == "asymptotic"
    assert ea.wilcoxon_method(list(range(1, 51))) == "exact"
    assert ea.wilcoxon_method(list(range(1, 52))) == "asymptotic"


# ------------------------------------------------------------------ Holm and comparison families
def test_holm_is_applied_per_data_family_comparison_family_and_metric() -> None:
    rng = np.random.default_rng(5)
    noise = {(f, a, s): float(rng.normal()) for f in FAMILIES for a in
             [x.name for x in ARMS] for s in ea.SEEDS}  # fmt: skip
    recs = _design(lambda f, a, s: {"completion": noise[(f, a, s)],
                                    "conflicts_total": noise[(f, a, s)] * 3})  # fmt: skip
    rows = ea.comparisons(ea.index(recs)[0], n_boot=200)
    sizes = {"off": 4, "h4": 2, "f1": 2}
    blocks: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for r in rows:
        blocks.setdefault((r["family"], r["comparison_family"], r["metric"]), []).append(r)
    for (_, cfam, _), block in blocks.items():
        if cfam == "f2":
            assert all(r["p"] is None and r["holm_p"] is None for r in block)
            continue
        assert {r["holm_m"] for r in block} == {sizes[cfam]} == {len(block)}
        assert [r["holm_p"] for r in block] == holm([r["p"] for r in block])
        assert all(r["significant"] == (r["holm_p"] < ea.ALPHA) for r in block)
    # the three data families are never mixed: changing maze data leaves the other rows intact
    recs2 = [{**r, "completion": r["completion"] + 5 * (r["seed"] % 2)}
             if r["level"] == "e7-maze" else r for r in recs]  # fmt: skip
    rows2 = ea.comparisons(ea.index(recs2)[0], n_boot=200)
    for r, r2 in zip(rows, rows2, strict=True):
        if r["family"] != "e7-maze":
            assert r == r2


def test_flow_caveat_when_either_arm_leaves_tasks_undelivered() -> None:
    recs = _design(lambda f, a, s: {"completion": 0.5} if a == "madql-s2-off" else {})
    rows = ea.comparisons(ea.index(recs)[0], n_boot=200)
    flow = [r for r in rows if r["metric"] == "flow_time_delivered_only"]
    assert flow and all(r["flow_caveat"] == ("madql-s2-off" in (r["x"], r["y"])) for r in flow)
    assert all("flow_caveat" not in r for r in rows if r["metric"] == "completion")


def test_concentration() -> None:
    c = ea.concentration([0, 0, 10, 1, 1, 1, 1, 1, 5])
    assert c["max"] == 10 and c["zero_seeds"] == 2 and c["median"] == 1
    assert c["top5_share"] == pytest.approx(18 / 20)
    assert ea.concentration([0, 0])["top5_share"] == 0.0


# ------------------------------------------------------------------ reproducibility
def test_tables_are_reproducible(tmp_path: Path) -> None:
    rng = np.random.default_rng(11)
    recs = _design(lambda f, a, s: {"completion": float(rng.random()),
                                    "mean_flow_time": float(rng.random() * 50)})  # fmt: skip
    path = tmp_path / "records.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in recs), "utf-8")
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    a1 = ea.analyse(path, with_sources=False)
    a2 = ea.analyse(path, with_sources=False)
    assert json.dumps(a1, default=str) == json.dumps(a2, default=str)
    assert ea.render(a1) == ea.render(a2)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before  # input never written


@pytest.mark.skipif(not REAL.is_file(), reason="E7 campaign records not present (git-ignored)")
def test_real_records_are_intact_and_complete(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)
    want = (ROOT / "results/final/e7/records.sha256").read_text("utf-8").split()[0]
    assert hashlib.sha256(REAL.read_bytes()).hexdigest() == want
    a = ea.analyse(REAL, with_sources=False)
    i = a["integrity"]
    assert i["records"] == i["expected"] == 900 and not i["missing"] and not i["not_ok"]
    assert all(r["n_pairs"] + r["excluded"] == 50 for r in a["comparisons"])
