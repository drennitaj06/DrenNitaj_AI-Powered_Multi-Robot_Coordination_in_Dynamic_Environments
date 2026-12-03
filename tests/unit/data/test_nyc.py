"""K2 NYC (protocol Revision 4 §7.2-§7.5, §8) on a synthetic train.zip in the competition schema:
reading inside the archive, filters 1-6 and their order, R4-3, R4-4, the generator (determinism,
RNG isolation, snapping, Bernoulli arrivals, cap guard), the manifest and the gate."""

from __future__ import annotations

import csv
import io
import json
import shutil
import zipfile
from collections import deque
from pathlib import Path

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from robocoord.core.grid import OccupancyGrid
from robocoord.data import gate, geo, manifest, nyc
from robocoord.experiments.final_eval import spec_sha256
from robocoord.marl.scenarios import LEVELS

ROOT = Path(__file__).resolve().parents[3]
TOML = ROOT / "configs" / "data" / "fidelity.toml"
HEADER = list(nyc.EXPECTED_COLUMNS)

# special rows (their ids are checked after filtering)
SPECIAL = {
    "bad_ts": ("not-a-date", -73.98, 40.75, -73.97, 40.76),
    "bad_coord": ("2016-03-02 10:00:00", "abc", 40.75, -73.97, 40.76),
    "outside": ("2016-03-02 10:00:00", -73.50, 40.75, -73.97, 40.76),
    "ident_outside": ("2016-03-02 10:00:00", -73.50, 40.75, -73.50, 40.75),  # removed by f3
    "ident": ("2016-03-02 11:00:00", -73.981, 40.751, -73.981, 40.751),  # removed by f4
    "same_cell": ("2016-03-02 12:00:00", -73.9800, 40.7500, -73.97999, 40.75001),  # f6
    "dup_a": ("2016-03-03 13:00:00", -73.990, 40.740, -73.960, 40.770),
    "dup_b": ("2016-03-03 13:00:00", -73.990, 40.740, -73.960, 40.770),  # same except id
    "corner_1": ("2016-03-04 14:00:00", -74.025, 40.705, -73.98, 40.75),  # beyond 1st pct: f5
}


def _write_zip(path: Path, n: int = 600, header: list[str] | None = None) -> list[str]:
    """``n`` regular trips (every hour of the week represented) plus the special rows."""
    rng = np.random.default_rng(7)
    ids, rows = [], []
    for i in range(n):
        day, hour = 1 + i % 7, i % 24  # 2016-02-29 is a Monday; days 1-7 = Mar 1-7
        lon = rng.uniform(-74.00, -73.95, 2)
        lat = rng.uniform(40.72, 40.78, 2)
        ids.append(f"r{i}")
        rows.append([f"r{i}", "1", f"2016-03-{day:02d} {hour:02d}:10:00",
                     f"2016-03-{day:02d} {hour:02d}:30:00", "1", lon[0], lat[0], lon[1], lat[1],
                     "N", "1200"])  # fmt: skip
    for name, (ts, plon, plat, dlon, dlat) in SPECIAL.items():
        ids.append(name)
        rows.append([name, "2", ts, ts, "1", plon, plat, dlon, dlat, "N", "600"])
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header or HEADER)
    w.writerows(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("train.csv", buf.getvalue())
    return ids


def _repo(tmp_path: Path) -> Path:
    """data/raw/nyc-taxi/{train.zip, mirror dataset-metadata.json (CC0)} + configs/data TOML."""
    raw = tmp_path / "data" / "raw" / "nyc-taxi"
    _write_zip(raw / "train.zip")
    (raw / "dataset-metadata.json").write_text(json.dumps(
        {"info": {"ownerUser": "yasserh", "datasetSlug": "nyc-taxi-trip-duration",
                  "licenses": [{"name": "CC0-1.0"}]}}), "utf-8")  # fmt: skip
    (tmp_path / "configs" / "data").mkdir(parents=True)
    shutil.copy(TOML, tmp_path / "configs" / "data" / "fidelity.toml")
    return tmp_path


def _prepared(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    repo = _repo(tmp_path)
    raw, proc = repo / "data" / "raw" / "nyc-taxi", repo / "data" / "processed" / "nyc-taxi"
    man, toml = (
        repo / "data" / "manifests" / "nyc-taxi.json",
        repo / "configs" / "data" / "fidelity.toml",
    )
    nyc.prepare_nyc(raw, proc, man, toml)
    return raw, proc, man, toml


# ------------------------------------------------------------------ reading and filters
def test_reads_inside_the_archive_and_checks_the_schema(tmp_path: Path) -> None:
    z = tmp_path / "train.zip"
    ids = _write_zip(z)
    rows = nyc.read_rows(z)
    assert rows.n == len(ids) and rows.header == HEADER
    assert sorted(p.name for p in tmp_path.iterdir()) == ["train.zip"]  # nothing extracted
    bad = tmp_path / "bad.zip"
    _write_zip(bad, header=[c for c in HEADER if c != "dropoff_latitude"] + ["x"])
    with pytest.raises(ValueError, match="dropoff_latitude"):
        nyc.read_rows(bad)


def test_filters_run_in_protocol_order(tmp_path: Path) -> None:
    z = tmp_path / "train.zip"
    ids = _write_zip(z)
    raw = nyc.read_rows(z)
    cfg = nyc.load_config(TOML)
    pop = nyc.apply_filters(raw, cfg)
    c = pop.counts
    assert c["rows"] - c["after_f1"] == 1  # bad timestamp
    assert c["after_f1"] - c["after_f2"] == 1  # unparsable coordinate
    assert c["after_f2"] - c["after_f3"] == 2  # outside the study box (incl. identical-outside)
    assert c["after_f3"] - c["after_f4"] == 1  # identical coordinates inside the box only
    kept = {ids[i] for i in pop.rows}
    assert not {"bad_ts", "bad_coord", "outside", "ident_outside", "ident", "corner_1"} & kept
    assert {"dup_a", "dup_b"} <= kept  # rows identical except id are not de-duplicated
    # the clip box is computed on the rows passing filters 1-4 (pickups and drop-offs pooled)
    m4 = [i for i, k in enumerate(ids) if k not in {"bad_ts", "bad_coord", "outside",
                                                    "ident_outside", "ident"}]  # fmt: skip
    lon0, lat0 = cfg.centre
    px, py = geo.project(raw.plon[m4], raw.plat[m4], lon0, lat0)
    dx, dy = geo.project(raw.dlon[m4], raw.dlat[m4], lon0, lat0)
    exp = geo.clip_box(np.concatenate([px, dx]), np.concatenate([py, dy]), *cfg.clip)
    assert (pop.clip.x_lo, pop.clip.y_hi) == pytest.approx((exp.x_lo, exp.y_hi))


def test_same_cell_filter_R4_3(tmp_path: Path) -> None:
    z = tmp_path / "train.zip"
    ids = _write_zip(z)
    pop = nyc.apply_filters(nyc.read_rows(z), nyc.load_config(TOML))
    assert "same_cell" not in {ids[i] for i in pop.rows}
    assert pop.counts["after_f5"] - pop.counts["after_f6"] >= 1
    assert not np.any(np.all(pop.pickup == pop.dropoff, axis=1))  # no same-cell row survives


# ------------------------------------------------------------------ manifest (R4-4, provenance)
def test_manifest_provenance_hashes_and_one_population(tmp_path: Path) -> None:
    raw, proc, man, toml = _prepared(tmp_path)
    m = json.loads(man.read_text("utf-8"))
    assert manifest.reproducible(m, raw, proc) == []
    assert m["fidelity_toml_sha256"] == manifest.sha256_file(toml)
    assert m["source"]["archive_sha256"] == manifest.sha256_file(raw / "train.zip")
    assert "nyc-taxi-trip-duration" in m["source"]["url"] and "yasserh" not in m["source"]["url"]
    assert "Competition Rules" in m["licence"]["licence"]
    assert "CC0" not in json.dumps(m["licence"]).replace("not CC0", "")  # the mirror is ignored
    assert "not an independent legal review" in m["licence"]["rules_acceptance"]
    table = np.load(proc / nyc.POPULATION)
    prof = json.loads((proc / nyc.PROFILE).read_text("utf-8"))
    assert table.shape[0] == m["statistics"]["n_src"] == prof["counts"]["after_f6"]
    lam = nyc.arrivals.profile(table[:, 4].astype(np.int64))
    assert np.allclose(lam, prof["lambda_hat"])  # λ̂ from exactly the stored population
    first = manifest.hash_tree(proc)
    nyc.prepare_nyc(raw, proc, man, toml)
    assert manifest.hash_tree(proc) == first  # deterministic


# ------------------------------------------------------------------ generator (§8)
def test_generator_is_deterministic_and_keeps_the_synthetic_instance(tmp_path: Path) -> None:
    _, proc, man, toml = _prepared(tmp_path)
    a, b = nyc.NycTaskSource(proc, man, toml), nyc.NycTaskSource(proc, man, toml)
    for sigma in (0, 1, 17):
        s1, s2 = a.sample(sigma), b.sample(sigma)
        assert spec_sha256(s1) == spec_sha256(s2)  # paired arms get byte-identical scenarios
        base = LEVELS["full"].sample(sigma)
        assert s1.grid.to_rows() == base.grid.to_rows() and s1.robots == base.robots
        assert s1.obstacles == base.obstacles and s1.map_events == base.map_events
        assert s1.max_steps == base.max_steps == 400 and s1.seed == sigma
        assert s1.arrivals.kind == "none"  # no random tasks at run time
        s1.validate()
    assert spec_sha256(a.sample(1)) != spec_sha256(a.sample(2))


def test_generator_rng_is_isolated(tmp_path: Path) -> None:
    _, proc, man, toml = _prepared(tmp_path)
    src = nyc.NycTaskSource(proc, man, toml)
    alone = spec_sha256(nyc.NycTaskSource(proc, man, toml).sample(9))
    for s in (3, 4, 5):
        src.sample(s)
    assert spec_sha256(src.sample(9)) == alone  # no state carried between scenarios


def test_tasks_bernoulli_and_order(tmp_path: Path) -> None:
    _, proc, man, toml = _prepared(tmp_path)
    src = nyc.NycTaskSource(proc, man, toml)
    spec, stats = src.generate(4)
    n_init = src.cfg.initial_tasks
    assert len(spec.tasks) == n_init + stats.arrival_draws - stats.dropped
    steps = list(stats.arrival_steps)
    assert steps == sorted(steps) and len(steps) == len(set(steps))  # ≤ 1 arrival per step
    assert all(0 <= t <= 200 for t in steps)
    assert all(t.release == 0 for t in spec.tasks[:n_init])
    for t in spec.tasks:
        assert spec.grid.is_free(t.pickup) and spec.grid.is_free(t.dropoff)
        assert t.pickup != t.dropoff and 1 <= t.priority <= 3


def test_cap_guard_stops_instead_of_clipping() -> None:
    cfg = nyc.load_config(TOML)
    lam = np.ones(168)
    lam[100] = 25.0  # r·λ̂ = 1.25 > 1
    with pytest.raises(nyc.CapGuardError, match="stopped"):
        nyc.check_cap(lam, cfg)
    at_cap = np.full(168, 20.0)  # r·λ̂ = 1 exactly: allowed, one arrival per step, no more
    nyc.check_cap(at_cap, cfg)
    steps = nyc.bernoulli_releases(np.random.default_rng(0), at_cap, 0, cfg)
    assert steps == list(range(0, 201))


def test_source_refuses_changed_constants_or_files(tmp_path: Path) -> None:
    _, proc, man, toml = _prepared(tmp_path)
    toml.write_text(toml.read_text("utf-8") + "\n# edited\n", "utf-8")
    with pytest.raises(nyc.FidelityConfigError, match="frozen constants changed"):
        nyc.NycTaskSource(proc, man, toml)
    with pytest.raises(nyc.FidelityConfigError):
        nyc.run_fidelity(proc, man, toml, seeds=range(3))
    _, proc2, man2, toml2 = _prepared(tmp_path / "b")
    (proc2 / nyc.PROFILE).write_text("{}", "utf-8")
    with pytest.raises(nyc.FidelityConfigError, match="differs from the manifest"):
        nyc.NycTaskSource(proc2, man2, toml2)


def test_fidelity_runs_on_a_seed_subset(tmp_path: Path) -> None:
    _, proc, man, toml = _prepared(tmp_path)
    res = nyc.run_fidelity(proc, man, toml, seeds=range(40))
    assert res["scenarios"] == 40 and res["N_task"] >= 40 * 16 - res["dropped_tasks"]
    assert 0.0 <= res["arrival"]["D"] <= 1.0
    assert res["spatial"]["verdict"] in {"pass", "fail", "inconclusive"}
    assert "K2 fidelity" in nyc.render_fidelity(res)


# ------------------------------------------------------------------ snapping (R4-2), property
def _bfs_dist(grid: OccupancyGrid, start: tuple[int, int]) -> dict[tuple[int, int], int]:
    seen = {start: 0}
    q = deque([start])
    while q:
        x, y = q.popleft()
        for n in ((x + 1, y), (x, y + 1), (x - 1, y), (x, y - 1)):
            if grid.in_bounds(n) and n not in seen:
                seen[n] = seen[(x, y)] + 1
                q.append(n)
    return seen


@settings(max_examples=60, deadline=None)
@given(rows=st.lists(st.text(alphabet="@.", min_size=6, max_size=6), min_size=6, max_size=6),
       cx=st.integers(0, 5), cy=st.integers(0, 5), seed=st.integers(0, 10_000))  # fmt: skip
def test_snap_is_nearest_free_and_deterministic(rows: list[str], cx: int, cy: int,
                                                seed: int) -> None:  # fmt: skip
    grid = OccupancyGrid.from_rows(rows)
    if grid.num_free() == 0:
        return
    cell, d = geo.snap(grid, (cx, cy), np.random.default_rng(seed))
    assert grid.is_free(cell)
    dist = _bfs_dist(grid, (cx, cy))
    assert d == dist[cell] == min(dist[c] for c in grid.free_cells())  # a nearest free cell
    again, _ = geo.snap(grid, (cx, cy), np.random.default_rng(seed))
    assert again == cell  # same stream → same tie choice


# ------------------------------------------------------------------ gate
def test_gate_reads_the_zip_and_ignores_the_mirror_metadata(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    d = gate.run_gate(repo / "data" / "raw", only=["K2"])["datasets"]["K2"]
    assert d["kaggle"] == "competition: nyc-taxi-trip-duration"
    assert d["files"]["train.zip!train.csv"]["csv"]["rows"] == len(SPECIAL) + 600
    assert d["files"]["dataset-metadata.json"]["ignored"] is True
    assert "Competition Rules" in d["licence"]["licence"]
    assert "CC0-1.0" not in json.dumps(d["licence"])  # the mirror's label is not used
    assert "competition rules accepted" in d["status"]
    req = {r["requirement"]: r["pass"] for r in d["requirements"]}
    assert req["K2 columns: pickup/drop-off timestamps and coordinates"]
    assert req["K2 pickup hour-of-day profile covers all 24 hours"]
    nyc.prepare_nyc(repo / "data" / "raw" / "nyc-taxi", repo / "data" / "processed" / "nyc-taxi",
                    repo / "data" / "manifests" / "nyc-taxi.json",
                    repo / "configs" / "data" / "fidelity.toml")  # fmt: skip
    d2 = gate.run_gate(repo / "data" / "raw", only=["K2"])["datasets"]["K2"]
    req2 = {r["requirement"]: r["pass"] for r in d2["requirements"]}
    assert req2["K2 manifest reproduces the raw and processed files"]
    assert req2["K2 manifest records the current fidelity.toml SHA-256"]
    assert req2["K2 manifest records the competition source and terms (not CC0)"]
    assert req2["K2 manifest records the archive's SHA-256"]
