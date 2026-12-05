"""K2 NYC taxi (Issue #7): preprocessing, the data-driven task generator and its fidelity check.

Follows protocol Revision 4 (``docs/research/2026-11-30-issue-7-8-evaluation-protocol.md``,
§7.2–§7.6 and §8) with the frozen constants of ``configs/data/fidelity.toml``. Nothing here is a
tunable: every constant is read from the TOML, whose SHA-256 is checked against the manifest.

* **Source (A11).** ``data/raw/nyc-taxi/train.zip`` from the Kaggle competition
  ``nyc-taxi-trip-duration`` ("Subject to Competition Rules"), read **inside the archive** (no
  extraction). The ``dataset-metadata.json`` of the ``yasserh`` mirror that may sit in the same
  folder is ignored.
* **Preprocessing (§7.2/§7.3, R4-3, R4-4).** Filters 1–6 in order; the clip box is computed on
  the rows passing filters 1–4; filter 6 removes rows whose unsnapped pickup and drop-off cells
  coincide. One population (the rows passing all six filters, in file order) feeds the arrival
  profile λ̂, the hour-of-day reference and the spatial reference. No other filter, no
  de-duplication (rows identical except ``id`` are kept).
* **Generator (§8).** ``NycTaskSource.sample(σ)`` is a pure function of (σ, constants,
  processed files): the synthetic ``LEVELS["full"]`` instance keeps its map, robots, obstacles,
  map events and horizon; its tasks and arrival specification are replaced by data-driven
  scheduled tasks drawn from one stream ``default_rng([crc32(tag), 1, σ])``. Arrivals are
  Bernoulli; the **cap guard** refuses to build a source if any hour-of-week has r·λ̂ > 1.
  Draw order: h₀; the Bernoulli draw of every step t = 0…200; for each task in creation order
  (initial, then arrivals by t) the row index, the pickup snap tie draw (if any) and the drop-off
  snap tie draw (if any), repeated on rejection (≤ 100 attempts); then the priorities of the
  tasks that were kept, in the same order (§8.2 step 5 after step 4).
* **Fidelity (§7.4/§7.5).** Over scenario seeds 0–9 999 (all, no early stop): D (hour-of-day
  KS distance of arrival releases vs source), r (Pearson of 64 pickup-block shares, sampled vs
  source) and the split-half ceiling r_ceil. The checker refuses to run if the TOML hash differs
  from the one in the manifest.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import tomllib
import zipfile
import zlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from robocoord.core.distance import DistanceOracle
from robocoord.data import arrivals, fidelity, geo, manifest
from robocoord.scenario.spec import ArrivalSpec, ScenarioSpec, TaskSpec

ARCHIVE = "train.zip"
MEMBER = "train.csv"
REQUIRED = ("pickup_datetime", "pickup_longitude", "pickup_latitude",
            "dropoff_longitude", "dropoff_latitude")  # fmt: skip
EXPECTED_COLUMNS = ("id", "vendor_id", "pickup_datetime", "dropoff_datetime", "passenger_count",
                    "pickup_longitude", "pickup_latitude", "dropoff_longitude",
                    "dropoff_latitude", "store_and_fwd_flag", "trip_duration")  # fmt: skip
POPULATION = "population.npy"  # int16 (n, 5): pickup x, y, drop-off x, y, hour-of-week
PROFILE = "profile.json"
FAMILY_ID = 1  # §8.2: family_id 1 = NYC

#: Provenance and terms (A11). Not an open-data licence; not a legal review.
NYC_SOURCE: dict[str, Any] = {
    "source": "Kaggle competition nyc-taxi-trip-duration (New York City Taxi Trip Duration)",
    "url": "https://www.kaggle.com/competitions/nyc-taxi-trip-duration",
    "data_url": "https://www.kaggle.com/competitions/nyc-taxi-trip-duration/data",
    "rules_url": "https://www.kaggle.com/competitions/nyc-taxi-trip-duration/rules",
    "file": "train.zip / train.csv",
    "original_data": "2016 NYC Yellow Cab trip records published by the NYC Taxi and Limousine "
                     "Commission (TLC), sampled and cleaned by Kaggle for the competition",
    "licence": "Subject to Competition Rules (not an open-data licence; not CC0)",
    "terms": [
        "Rules §7.A: after accepting the rules, the Competition Data may be used for the "
        "Competition, forum participation, academic research and education, and other "
        "non-commercial purposes.",
        "Rules §7.B: the data must not be transmitted, duplicated, published or redistributed "
        "to parties not participating in the Competition; no licence or ownership is granted.",
    ],
    "rules_acceptance": "The student confirmed on 2026-12-01 having personally accepted the "
                        "competition rules. Recorded as the student's statement; this is not "
                        "an independent legal review.",
    "project_use": "Academic, non-commercial; raw and derived NYC data stay local and "
                   "git-ignored; only aggregate results are reported.",
    "ignored": ["dataset-metadata.json (metadata of the yasserh/nyc-taxi-trip-duration mirror; "
                "not the source, not used)"],
}  # fmt: skip


class CapGuardError(RuntimeError):
    """R4-1: some hour-of-week needs more than one arrival per step (r·λ̂ > 1)."""


class FidelityConfigError(RuntimeError):
    """The frozen constants changed after the data were prepared (TOML hash mismatch)."""


# ------------------------------------------------------------------ frozen constants
@dataclass(frozen=True)
class NycConfig:
    toml_sha256: str
    box: tuple[float, float, float, float]  # lon_min, lon_max, lat_min, lat_max
    earth_radius: float
    clip: tuple[float, float]
    width: int
    height: int
    block: int
    rng_tag: str
    family_id: int
    steps_per_hour: int
    h0_range: tuple[int, int]
    window: tuple[int, int]
    rate: float
    arrival_rule: str
    cap_guard: bool
    initial_tasks: int
    redraw_limit: int
    snap_tie_rule: str
    priorities_initial: tuple[int, int]
    priorities_arrival: tuple[float, ...]
    horizon: int
    seeds: tuple[int, int]
    d_max: float
    r_min: float
    ceil_min: float

    @property
    def centre(self) -> tuple[float, float]:
        return (self.box[0] + self.box[1]) / 2, (self.box[2] + self.box[3]) / 2


def load_config(toml_path: Path) -> NycConfig:
    raw = toml_path.read_bytes()
    t = tomllib.loads(raw.decode("utf-8"))
    n, g, f = t["nyc"], t["generator"], t["fidelity"]
    b = n["study_box"]
    cfg = NycConfig(
        toml_sha256=hashlib.sha256(raw).hexdigest(),
        box=(b["lon_min"], b["lon_max"], b["lat_min"], b["lat_max"]),
        earth_radius=float(n["earth_radius_m"]), clip=tuple(n["clip_percentiles"]),
        width=int(t["grid"]["width"]), height=int(t["grid"]["height"]),
        block=int(t["grid"]["block"]),
        rng_tag=g["rng_tag"], family_id=int(g["family_id_nyc"]),
        steps_per_hour=int(g["steps_per_hour"]), h0_range=tuple(g["start_hour_of_week"]),
        window=tuple(g["arrival_window"]), rate=float(g["base_rate"]),
        arrival_rule=g["arrival_rule"], cap_guard=bool(g["cap_guard"]),
        initial_tasks=int(g["initial_tasks"]), redraw_limit=int(g["od_redraw_limit"]),
        snap_tie_rule=g["snap_tie_rule"], priorities_initial=tuple(g["priorities_initial"]),
        priorities_arrival=tuple(g["priorities_arrival_probs"]), horizon=int(g["horizon"]),
        seeds=tuple(f["scenario_seeds"]), d_max=float(f["arrival_ks_max"]),
        r_min=float(f["spatial_r_min"]), ceil_min=float(f["spatial_ceiling_min"]),
    )  # fmt: skip
    # the implementation must match the frozen values it does not read on every call
    if cfg.earth_radius != geo.EARTH_RADIUS_M:
        raise FidelityConfigError("earth radius in the TOML differs from data.geo")
    if cfg.arrival_rule != "bernoulli" or not cfg.cap_guard:
        raise FidelityConfigError("Revision 4 requires Bernoulli arrivals with the cap guard")
    if cfg.snap_tie_rule != "uniform_random_generator_stream":
        raise FidelityConfigError("Revision 4 requires the generator-stream snap tie rule")
    return cfg


# ------------------------------------------------------------------ reading
@dataclass
class RawRows:
    header: list[str]
    pickup_datetime: list[str]
    plon: npt.NDArray[np.float64]
    plat: npt.NDArray[np.float64]
    dlon: npt.NDArray[np.float64]
    dlat: npt.NDArray[np.float64]

    @property
    def n(self) -> int:
        return len(self.pickup_datetime)


def _float(v: str) -> float:
    try:
        x = float(v)
    except ValueError:
        return float("nan")
    return x if math.isfinite(x) else float("nan")


def read_rows(zip_path: Path, member: str = MEMBER) -> RawRows:
    """Stream ``member`` from the archive (no extraction). Raises on a missing required column."""
    with zipfile.ZipFile(zip_path) as z, z.open(member) as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8", newline=""))
        header = next(reader)
        missing = [c for c in REQUIRED if c not in header]
        if missing:
            raise ValueError(f"{zip_path}!{member}: missing required columns {missing}")
        ix = [header.index(c) for c in REQUIRED]
        ts: list[str] = []
        cols: list[list[float]] = [[], [], [], []]
        for row in reader:
            ts.append(row[ix[0]] if len(row) > ix[0] else "")
            for k in range(4):
                cols[k].append(_float(row[ix[k + 1]]) if len(row) > ix[k + 1] else float("nan"))
    return RawRows(header, ts, *(np.asarray(c, dtype=np.float64) for c in cols))


# ------------------------------------------------------------------ filters 1–6
@dataclass
class Population:
    """Rows passing filters 1–6, in file order, with their unsnapped cells (R4-4)."""

    rows: npt.NDArray[np.int64]  # row indices in the CSV (0-based, header excluded)
    pickup: npt.NDArray[np.int64]  # (n, 2) unsnapped pickup cells (x, y)
    dropoff: npt.NDArray[np.int64]  # (n, 2)
    hour_of_week: npt.NDArray[np.int64]
    hour_of_day: npt.NDArray[np.int64]
    clip: geo.Box
    counts: dict[str, int]


def _parse(ts: str) -> datetime | None:
    try:
        return datetime.fromisoformat(ts)
    except ValueError:
        return None


def apply_filters(raw: RawRows, cfg: NycConfig) -> Population:
    """Filters 1–6 of §7.2 in order (the clip box is computed after filter 4)."""
    when = [_parse(t) for t in raw.pickup_datetime]
    f1 = np.array([w is not None for w in when], dtype=bool)
    f2 = (
        np.isfinite(raw.plon)
        & np.isfinite(raw.plat)
        & np.isfinite(raw.dlon)
        & np.isfinite(raw.dlat)
    )
    lo0, lo1, la0, la1 = cfg.box
    with np.errstate(invalid="ignore"):
        f3 = ((raw.plon >= lo0) & (raw.plon <= lo1) & (raw.plat >= la0) & (raw.plat <= la1)
              & (raw.dlon >= lo0) & (raw.dlon <= lo1)
              & (raw.dlat >= la0) & (raw.dlat <= la1))  # fmt: skip
    f4 = ~((raw.plon == raw.dlon) & (raw.plat == raw.dlat))
    m1, m2 = f1, f1 & f2
    m3 = m2 & f3
    m4 = m3 & f4
    lon0, lat0 = cfg.centre
    px, py = geo.project(raw.plon, raw.plat, lon0, lat0)
    dx, dy = geo.project(raw.dlon, raw.dlat, lon0, lat0)
    if not m4.any():
        raise ValueError("no row passes filters 1–4")
    clip = geo.clip_box(np.concatenate([px[m4], dx[m4]]), np.concatenate([py[m4], dy[m4]]),
                        cfg.clip[0], cfg.clip[1])  # fmt: skip
    with np.errstate(invalid="ignore"):
        m5 = m4 & clip.contains(px, py) & clip.contains(dx, dy)
    idx5 = np.flatnonzero(m5)
    pcx, pcy = geo.to_cells(px[idx5], py[idx5], clip, cfg.width, cfg.height)
    dcx, dcy = geo.to_cells(dx[idx5], dy[idx5], clip, cfg.width, cfg.height)
    keep = ~((pcx == dcx) & (pcy == dcy))  # filter 6 (R4-3)
    rows = idx5[keep]
    hw = np.array([when[i].weekday() * 24 + when[i].hour for i in rows],
                  dtype=np.int64)  # fmt: skip
    counts = {"rows": raw.n, "after_f1": int(m1.sum()), "after_f2": int(m2.sum()),
              "after_f3": int(m3.sum()), "after_f4": int(m4.sum()), "after_f5": int(m5.sum()),
              "after_f6": int(rows.size)}  # fmt: skip
    return Population(rows, np.stack([pcx[keep], pcy[keep]], axis=1),
                      np.stack([dcx[keep], dcy[keep]], axis=1), hw, hw % 24, clip,
                      counts)  # fmt: skip


# ------------------------------------------------------------------ prepare
def prepare_nyc(raw_dir: Path, processed_dir: Path, manifest_path: Path,
                toml_path: Path) -> dict[str, Any]:  # fmt: skip
    """``robocoord data prepare nyc-taxi``: filters, population and λ̂ (local, git-ignored)
    and the committed provenance manifest. Deterministic."""
    cfg = load_config(toml_path)
    zpath = raw_dir / ARCHIVE
    raw = read_rows(zpath)
    pop = apply_filters(raw, cfg)
    lam = arrivals.profile(pop.hour_of_week)
    cap = arrivals.cap_report(lam, cfg.rate, cfg.window[1], cfg.steps_per_hour)
    processed_dir.mkdir(parents=True, exist_ok=True)
    table = np.concatenate([pop.pickup, pop.dropoff, pop.hour_of_week[:, None]], axis=1)
    np.save(processed_dir / POPULATION, table.astype(np.int16), allow_pickle=False)
    profile = {"format": 1, "lambda_hat": [round(float(v), 12) for v in lam],
               "clip_box_m": [pop.clip.x_lo, pop.clip.x_hi, pop.clip.y_lo, pop.clip.y_hi],
               "clip_box_aspect": pop.clip.aspect, "counts": pop.counts,
               "projection_centre": list(cfg.centre), "grid": [cfg.width, cfg.height]}  # fmt: skip
    (processed_dir / PROFILE).write_text(json.dumps(profile, sort_keys=True, indent=1) + "\n",
                                         encoding="utf-8", newline="\n")  # fmt: skip
    stats = {
        "filter_counts": pop.counts,
        "removed": {"f1_timestamp": pop.counts["rows"] - pop.counts["after_f1"],
                    "f2_coordinates": pop.counts["after_f1"] - pop.counts["after_f2"],
                    "f3_study_box": pop.counts["after_f2"] - pop.counts["after_f3"],
                    "f4_identical_coordinates": pop.counts["after_f3"] - pop.counts["after_f4"],
                    "f5_clip_box": pop.counts["after_f4"] - pop.counts["after_f5"],
                    "f6_same_cell_R4_3": pop.counts["after_f5"] - pop.counts["after_f6"]},
        "n_src": int(pop.rows.size),
        "one_population_R4_4": True,
        "clip_box_aspect": pop.clip.aspect,
        "cell_size_m": [(pop.clip.x_hi - pop.clip.x_lo) / cfg.width,
                        (pop.clip.y_hi - pop.clip.y_lo) / cfg.height],
        "cap_R4_1": {"max_lambda": cap.max_lambda, "threshold": cap.cap_threshold,
                     "capped_hours": list(cap.capped_hours), "workload_ratio": cap.workload_ratio},
        "empty_hours_of_week": int((np.bincount(pop.hour_of_week, minlength=168) == 0).sum()),
        "duplicate_rows_kept": "rows identical except id are not removed (no such filter)",
    }  # fmt: skip
    m = manifest.build(
        "nyc-taxi",
        source={**NYC_SOURCE, "archive_sha256": manifest.sha256_file(zpath),
                "member": MEMBER, "prepared": datetime.now(UTC).date().isoformat()},
        licence={"licence": NYC_SOURCE["licence"], "terms": NYC_SOURCE["terms"],
                 "rules_acceptance": NYC_SOURCE["rules_acceptance"],
                 "review": "competition rules read 2026-12-01; acceptance confirmed by the "
                           "student; no independent legal review"},
        raw_root=raw_dir, processed_root=processed_dir,
        parameters={"protocol": "Revision 4 §7.2-§7.3", "filters": "1-6 in order",
                    "clip_box_from": "rows passing filters 1-4", "grid": [cfg.width, cfg.height],
                    "projection_centre": list(cfg.centre), "hour": "local time as written"},
        statistics=stats,
    )  # fmt: skip
    m["fidelity_toml_sha256"] = cfg.toml_sha256
    manifest.write(m, manifest_path)
    return stats


# ------------------------------------------------------------------ generator (§8)
@dataclass(frozen=True)
class GenerationStats:
    h0: int
    arrival_steps: tuple[int, ...]  # release steps of the arrival tasks that were kept
    arrival_draws: int  # Bernoulli successes (releases produced)
    dropped: int  # tasks whose OD draw was exhausted (100 attempts)
    pickup_cells: tuple[tuple[int, int], ...]  # snapped pickups of all kept tasks
    snap_distances: tuple[int, ...]  # every snapped endpoint of every kept task


def bernoulli_releases(rng: np.random.Generator, lam: npt.NDArray[np.float64], h0: int,
                       cfg: NycConfig) -> list[int]:  # fmt: skip
    """§8.2 step 3: one draw per step t = 0…until, in step order; at most one arrival per step."""
    out = []
    for t in range(cfg.window[0], cfg.window[1] + 1):
        p = min(1.0, cfg.rate * float(lam[(h0 + t // cfg.steps_per_hour) % 168]))
        if rng.random() < p:
            out.append(t)
    return out


def check_cap(lam: npt.NDArray[np.float64], cfg: NycConfig) -> arrivals.CapReport:
    """R4-1: refuse (never clip, never switch to Poisson) if some hour has r·λ̂ > 1."""
    rep = arrivals.cap_report(lam, cfg.rate, cfg.window[1], cfg.steps_per_hour)
    if rep.capped:
        raise CapGuardError(
            f"r·λ̂ > 1 in {len(rep.capped_hours)} hour(s) of the week {list(rep.capped_hours)[:10]} "
            f"(max λ̂ = {rep.max_lambda:.3f} > {rep.cap_threshold:g}); NYC generation stopped"
        )
    return rep


class NycTaskSource:
    """Scenario source for the E7 NYC family: ``sample(σ) -> ScenarioSpec`` (§8)."""

    def __init__(self, processed_dir: Path, manifest_path: Path, toml_path: Path,
                 *, verify_files: bool = True) -> None:  # fmt: skip
        self.cfg = load_config(toml_path)
        m = json.loads(manifest_path.read_text("utf-8"))
        if m.get("fidelity_toml_sha256") != self.cfg.toml_sha256:
            raise FidelityConfigError(
                f"fidelity.toml SHA-256 {self.cfg.toml_sha256} differs from the manifest's "
                f"{m.get('fidelity_toml_sha256')}: the frozen constants changed"
            )
        if verify_files:
            for name in (POPULATION, PROFILE):
                if manifest.sha256_file(processed_dir / name) != m["processed_files"].get(name):
                    raise FidelityConfigError(f"{name} differs from the manifest")
        table = np.load(processed_dir / POPULATION, allow_pickle=False).astype(np.int64)
        prof = json.loads((processed_dir / PROFILE).read_text("utf-8"))
        self.pickup, self.dropoff = table[:, 0:2], table[:, 2:4]
        self.hour_of_week = table[:, 4]
        self.lam = np.asarray(prof["lambda_hat"], dtype=np.float64)
        if not np.allclose(self.lam, arrivals.profile(self.hour_of_week), atol=1e-9):
            raise FidelityConfigError("λ̂ is not the profile of the stored population (R4-4)")
        self.cap = check_cap(self.lam, self.cfg)
        self.n_src = int(table.shape[0])

    def sample(self, sigma: int) -> ScenarioSpec:
        return self.generate(sigma)[0]

    def generate(self, sigma: int) -> tuple[ScenarioSpec, GenerationStats]:
        from robocoord.data import geo as g
        from robocoord.marl.scenarios import LEVELS

        cfg = self.cfg
        base = LEVELS["full"].sample(sigma)
        grid = base.grid
        oracle = DistanceOracle(grid)
        rng = np.random.default_rng([zlib.crc32(cfg.rng_tag.encode()), cfg.family_id, sigma])
        h0 = int(rng.integers(cfg.h0_range[0], cfg.h0_range[1] + 1))
        releases = bernoulli_releases(rng, self.lam, h0, cfg)
        plan = [(0, False)] * cfg.initial_tasks + [(t, True) for t in releases]
        kept: list[tuple[tuple[int, int], tuple[int, int], int, bool]] = []
        snaps: list[int] = []
        dropped = 0
        for release, is_arrival in plan:
            for _ in range(cfg.redraw_limit):
                i = int(rng.integers(0, self.n_src))
                pc, pd = g.snap(grid, (int(self.pickup[i, 0]), int(self.pickup[i, 1])), rng)
                dc, dd = g.snap(grid, (int(self.dropoff[i, 0]), int(self.dropoff[i, 1])), rng)
                if pc != dc and oracle.reachable(pc, dc):
                    kept.append((pc, dc, release, is_arrival))
                    snaps += [pd, dd]
                    break
            else:
                dropped += 1
        lo, hi = cfg.priorities_initial
        probs = np.asarray(cfg.priorities_arrival, dtype=np.float64)
        tasks = []
        for pc, dc, release, is_arrival in kept:
            prio = (int(rng.choice(len(probs), p=probs)) + 1 if is_arrival
                    else int(rng.integers(lo, hi + 1)))  # fmt: skip
            tasks.append(TaskSpec(pc, dc, prio, release))
        spec = replace(base, name=f"e7-nyc-s{sigma}", tasks=tuple(tasks), arrivals=ArrivalSpec())
        spec.validate()
        stats = GenerationStats(
            h0=h0, arrival_steps=tuple(r for _, _, r, a in kept if a), arrival_draws=len(releases),
            dropped=dropped, pickup_cells=tuple(pc for pc, _, _, _ in kept),
            snap_distances=tuple(snaps),
        )  # fmt: skip
        return spec, stats


# ------------------------------------------------------------------ fidelity (§7.4/§7.5)
def _gen_chunk(args: tuple[str, str, str, Sequence[int]]) -> dict[str, Any]:
    processed, man, toml, seeds = args
    src = NycTaskSource(Path(processed), Path(man), Path(toml), verify_files=False)
    hours: list[int] = []
    cells: list[tuple[int, int]] = []
    snaps: list[int] = []
    n_rel = dropped = draws = n_task = 0
    for s in seeds:
        spec, st = src.generate(s)
        hours += [(st.h0 + t // src.cfg.steps_per_hour) % 24 for t in st.arrival_steps]
        cells += list(st.pickup_cells)
        snaps += list(st.snap_distances)
        n_rel += len(st.arrival_steps)
        draws += st.arrival_draws
        dropped += st.dropped
        n_task += len(spec.tasks)
    return {"hours": np.bincount(hours, minlength=24).tolist(),
            "cells": np.bincount([y * src.cfg.width + x for x, y in cells],
                                 minlength=src.cfg.width * src.cfg.height).tolist(),
            "snaps": np.bincount(snaps).tolist() if snaps else [0], "n_rel": n_rel,
            "arrival_draws": draws, "dropped": dropped, "n_task": n_task,
            "seeds": len(seeds)}  # fmt: skip


def run_fidelity(processed_dir: Path, manifest_path: Path, toml_path: Path,
                 *, workers: int = 1,
                 seeds: Iterable[int] | None = None) -> dict[str, Any]:  # fmt: skip
    """§7.4 statistics and §7.5 verdicts over the frozen scenario seeds (default 0–9 999, all)."""
    src = NycTaskSource(processed_dir, manifest_path, toml_path)  # verifies hashes + cap guard
    cfg = src.cfg
    seed_list = list(range(cfg.seeds[0], cfg.seeds[1] + 1) if seeds is None else seeds)
    chunks = [seed_list[i :: max(workers, 1)] for i in range(max(workers, 1))]
    args = [(str(processed_dir), str(manifest_path), str(toml_path), c) for c in chunks if c]
    if workers > 1:
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(workers) as ex:
            parts = list(ex.map(_gen_chunk, args))
    else:
        parts = [_gen_chunk(a) for a in args]
    hours = np.sum([p["hours"] for p in parts], axis=0)
    cells = np.sum([p["cells"] for p in parts], axis=0)
    width = max(len(p["snaps"]) for p in parts)
    snaps = np.sum([np.pad(p["snaps"], (0, width - len(p["snaps"]))) for p in parts], axis=0)
    # sampled hour-of-day / pickup cells, expanded from counts (order does not matter)
    sim_hours = np.repeat(np.arange(24), hours)
    sim_cells = np.stack(np.divmod(np.repeat(np.arange(cells.size), cells), cfg.width)[::-1], 1)
    src_cells = src.pickup
    d = fidelity.hour_of_day_distance(sim_hours.tolist(), (src.hour_of_week % 24).tolist())
    q_src = fidelity.block_shares(src_cells, cfg.width, cfg.height, cfg.block)
    q_sim = fidelity.block_shares(sim_cells, cfg.width, cfg.height, cfg.block)
    r = fidelity.pearson(q_sim, q_src)
    r_ceil = fidelity.split_half_ceiling(src_cells, cfg.width, cfg.height, cfg.block)
    n_snap = int(snaps.sum())
    dist = np.arange(snaps.size)
    p95 = int(dist[np.searchsorted(np.cumsum(snaps), 0.95 * n_snap)]) if n_snap else 0
    return {
        "protocol": "Revision 4 §7.4-§7.5", "fidelity_toml_sha256": cfg.toml_sha256,
        "seeds": [seed_list[0], seed_list[-1]], "scenarios": len(seed_list),
        "n_src": src.n_src, "N_rel": int(sum(p["n_rel"] for p in parts)),
        "arrival_draws": int(sum(p["arrival_draws"] for p in parts)),
        "N_task": int(sum(p["n_task"] for p in parts)),
        "dropped_tasks": int(sum(p["dropped"] for p in parts)),
        "cap": {"max_lambda": src.cap.max_lambda, "capped_hours": list(src.cap.capped_hours)},
        "arrival": {"D": d, "threshold": cfg.d_max,
                    "verdict": "pass" if d <= cfg.d_max else "fail"},
        "spatial": {"r": r, "r_ceil": r_ceil, "r_min": cfg.r_min, "ceil_min": cfg.ceil_min,
                    "verdict": fidelity.verdict_spatial(r, r_ceil, cfg.r_min, cfg.ceil_min)},
        "snap": {"endpoints": n_snap,
                 "share_snapped": float(1 - snaps[0] / n_snap) if n_snap else 0.0,
                 "mean": float((dist * snaps).sum() / n_snap) if n_snap else 0.0, "p95": p95},
        "detail": {"hour_share_sim": (hours / hours.sum()).tolist(),
                   "hour_share_src": fidelity.hour_shares(src.hour_of_week % 24).tolist(),
                   "block_share_sim": q_sim.tolist(), "block_share_src": q_src.tolist()},
    }  # fmt: skip


def render_fidelity(res: dict[str, Any]) -> str:
    a, s, n = res["arrival"], res["spatial"], res["snap"]
    passed = a["verdict"] == "pass" and s["verdict"] == "pass"
    return "\n".join([
        "# NYC (K2) fidelity check (protocol Revision 4 §7.4-§7.5)", "",
        f"- fidelity.toml SHA-256: `{res['fidelity_toml_sha256']}`",
        f"- scenario seeds {res['seeds'][0]}–{res['seeds'][1]} ({res['scenarios']} scenarios, "
        "all; generation only, no episode)",
        f"- source population n_src = {res['n_src']}; arrival releases N_rel = {res['N_rel']} "
        f"(Bernoulli draws {res['arrival_draws']}); tasks N_task = {res['N_task']}; "
        f"dropped after 100 OD attempts = {res['dropped_tasks']}",
        f"- cap guard (R4-1): max λ̂ = {res['cap']['max_lambda']:.4f}, capped hours "
        f"{res['cap']['capped_hours']}", "",
        "| check | statistic | threshold | verdict |", "|---|---|---|---|",
        f"| arrivals (hour of day) | D = {a['D']:.5f} | D ≤ {a['threshold']} | {a['verdict']} |",
        f"| spatial (64 pickup blocks) | r = {s['r']:.5f} | r ≥ {s['r_min']} | {s['verdict']} |",
        f"| spatial noise ceiling | r_ceil = {s['r_ceil']:.5f} | r_ceil ≥ {s['ceil_min']} | "
        f"{'pass' if s['r_ceil'] >= s['ceil_min'] else 'fail (inconclusive)'} |", "",
        f"Snapping (reported, not thresholded): {n['share_snapped']:.4f} of {n['endpoints']} "
        f"endpoints snapped; mean distance {n['mean']:.4f} steps; 95th percentile {n['p95']}.", "",
        f"**K2 fidelity: {'PASS' if passed else 'NOT PASSED'}** (every applicable check must pass; "
        "an inconclusive spatial check is not a pass).", "",
    ])  # fmt: skip


__all__ = ["NYC_SOURCE", "CapGuardError", "FidelityConfigError", "NycTaskSource",
           "apply_filters", "bernoulli_releases", "check_cap", "load_config", "prepare_nyc",
           "read_rows", "render_fidelity", "run_fidelity"]  # fmt: skip
