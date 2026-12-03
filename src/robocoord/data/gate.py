"""Verification gate for the provisional Kaggle datasets (``06`` §5.1, Issue #7 step 1).

Read-only. For each dataset folder under ``data/raw/`` it records:

1. **Files:** every file with its size and SHA-256 (the provenance anchor, since Kaggle serves
   the latest version of a dataset).
2. **Licence:** the licence entries of ``dataset-metadata.json`` written by
   ``kaggle datasets metadata`` (if present), or a fixed provenance / terms record (K2). The gate
   only *records* the label. Reviewing the terms is a separate human step whose outcome is
   recorded in the dataset's manifest (``data/manifests/<dataset>.json``, ``licence.review``).
   For K3 the gate reads that field at run time and shows it in the dataset's ``status``; the
   technical PASS / FAIL never depends on it.
3. **Schema:** for every CSV, the header, row count and, per column, the inferred type, the
   missing-value rate and the numeric / datetime range. Other files: extension counts and, for
   ``.npy``, shape, dtype and distinct values (a cheap probe of maze encodings).
4. **Requirements and suitability:** the fields ``06`` §4 needs for each candidate (K1 Olist,
   K2 NYC taxi, K3 mazes) and simple suitability statistics (coordinate density inside the
   study region, a non-degenerate slack distribution, a grid-convertible maze encoding).

The gate reports facts and a per-requirement pass / fail. It does **not** declare a dataset
integrated: the final verdict is recorded in ``06`` after the licence review.

Usage::

    python -m robocoord.data.gate --raw data/raw --out results/data_gate
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import zipfile
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import IO, Any

import numpy as np

#: Manhattan bounding box used for the K2 density check (a coarse rectangle around the island,
#: lon −74.03…−73.90, lat 40.70…40.88; documented as an approximation, not a borough polygon).
MANHATTAN = (-74.03, 40.70, -73.90, 40.88)
#: São Paulo municipality, coarse bounding box for the K1 density check (lon, lat).
SAO_PAULO = (-46.83, -24.01, -46.36, -23.36)

_MISSING = {"", "na", "nan", "null", "none"}


# --------------------------------------------------------------------------- column statistics
@dataclass
class ColumnStats:
    """Streaming statistics of one CSV column."""

    name: str
    n: int = 0
    missing: int = 0
    ints: int = 0
    floats: int = 0
    datetimes: int = 0
    other: int = 0
    lo: float = math.inf
    hi: float = -math.inf
    t_lo: str | None = None
    t_hi: str | None = None
    distinct: set[str] = field(default_factory=set)
    distinct_overflow: bool = False

    def add(self, raw: str) -> None:
        self.n += 1
        v = raw.strip()
        if v.lower() in _MISSING:
            self.missing += 1
            return
        if not self.distinct_overflow:
            self.distinct.add(v)
            if len(self.distinct) > 50:
                self.distinct_overflow = True
                self.distinct.clear()
        try:
            x = float(v)
        except ValueError:
            x = None
        if x is not None and math.isfinite(x):
            if v.lstrip("+-").isdigit():
                self.ints += 1
            else:
                self.floats += 1
            self.lo, self.hi = min(self.lo, x), max(self.hi, x)
            return
        if _is_datetime(v):
            self.datetimes += 1
            if self.t_lo is None or v < self.t_lo:
                self.t_lo = v
            if self.t_hi is None or v > self.t_hi:
                self.t_hi = v
            return
        self.other += 1

    def summary(self) -> dict[str, Any]:
        present = self.n - self.missing
        counts = {"int": self.ints, "float": self.floats, "datetime": self.datetimes,
                  "string": self.other}  # fmt: skip
        kind = max(counts, key=lambda k: counts[k]) if present else "empty"
        if kind == "int" and self.floats:
            kind = "float"
        out: dict[str, Any] = {
            "type": kind,
            "missing_rate": round(self.missing / self.n, 6) if self.n else None,
            "type_mix": {k: v for k, v in counts.items() if v},
        }
        if self.ints or self.floats:
            out["min"], out["max"] = self.lo, self.hi
        if self.datetimes:
            out["first"], out["last"] = self.t_lo, self.t_hi
        out["distinct"] = None if self.distinct_overflow else len(self.distinct)
        return out


def _is_datetime(v: str) -> bool:
    if len(v) < 8 or not v[:4].isdigit() or v[4] not in "-/":
        return False
    try:
        datetime.fromisoformat(v.replace("/", "-"))
    except ValueError:
        return False
    return True


def sha256(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


ARCHIVE_SEP = "!"  # "<archive>.zip!<member>.csv" names a CSV read inside an archive


@contextmanager
def open_text(root: Path, name: str) -> Iterator[IO[str]]:
    """A CSV below ``root`` as text: a plain file, or ``<archive>.zip!<member>`` read inside the
    archive without extracting it."""
    if ARCHIVE_SEP in name:
        archive, member = name.split(ARCHIVE_SEP, 1)
        with zipfile.ZipFile(root / archive) as z, z.open(member) as raw:
            yield io.TextIOWrapper(raw, encoding="utf-8", errors="replace", newline="")
    else:
        with (root / name).open(newline="", encoding="utf-8", errors="replace") as f:
            yield f


def profile_csv(path: Path, max_rows: int | None = None) -> dict[str, Any]:
    """Header, row count and per-column statistics, streaming (no full load)."""
    with path.open(newline="", encoding="utf-8", errors="replace") as f:
        return _profile_stream(f, max_rows)


def _profile_stream(f: IO[str], max_rows: int | None = None) -> dict[str, Any]:
    reader = csv.reader(f)
    header = next(reader, [])
    cols = [ColumnStats(h) for h in header]
    rows = bad = 0
    for row in reader:
        if max_rows is not None and rows >= max_rows:
            break
        rows += 1
        if len(row) != len(cols):
            bad += 1
            continue
        for c, v in zip(cols, row, strict=True):
            c.add(v)
    return {"header": header, "rows": rows, "malformed_rows": bad,
            "columns": {c.name: c.summary() for c in cols}}  # fmt: skip


def profile_npy(path: Path) -> dict[str, Any]:
    try:
        a = np.load(path, mmap_mode="r", allow_pickle=False)
    except Exception as exc:  # report, never fail the gate run
        return {"error": f"{type(exc).__name__}: {exc}"}
    out: dict[str, Any] = {"shape": list(a.shape), "dtype": str(a.dtype)}
    if a.size and a.size <= 50_000_000 and a.dtype.kind in "biu":
        vals = np.unique(np.asarray(a[: min(len(a), 50)]))
        out["distinct_values_first_50"] = vals[:20].tolist()
    return out


# --------------------------------------------------------------------------- requirements
Check = dict[str, Any]


def _req(name: str, ok: bool, detail: str) -> Check:
    return {"requirement": name, "pass": bool(ok), "detail": detail}


def _find_csv(files: dict[str, Any], must: Iterable[str]) -> str | None:
    must = set(must)
    for name, info in files.items():
        cols = set((info.get("csv") or {}).get("header", []))
        if must <= cols:
            return name
    return None


def _coord_share(root: Path, name: str, lon: str, lat: str,
                 box: tuple[float, float, float, float],
                 limit: int = 2_000_000) -> tuple[float | None, int]:  # fmt: skip
    """Share of rows whose (lon, lat) lies inside ``box``; streamed, capped at ``limit``."""
    inside = total = 0
    with open_text(root, name) as f:
        for row in csv.DictReader(f):
            if total >= limit:
                break
            try:
                x, y = float(row[lon]), float(row[lat])
            except (KeyError, ValueError, TypeError):
                continue
            total += 1
            inside += box[0] <= x <= box[2] and box[1] <= y <= box[3]
    return (inside / total if total else None), total


def _hour_profile(root: Path, name: str, col: str, limit: int = 2_000_000) -> list[int]:
    hours = [0] * 24
    with open_text(root, name) as f:
        for i, row in enumerate(csv.DictReader(f)):
            if i >= limit:
                break
            try:
                hours[datetime.fromisoformat(row[col]).hour] += 1
            except (KeyError, ValueError, TypeError):
                continue
    return hours


def check_nyc(root: Path, files: dict[str, Any]) -> list[Check]:
    need = ("pickup_datetime", "dropoff_datetime", "pickup_longitude", "pickup_latitude",
            "dropoff_longitude", "dropoff_latitude")  # fmt: skip
    name = _find_csv(files, need)
    out = [_req("K2 columns: pickup/drop-off timestamps and coordinates", name is not None,
                name or f"no CSV has all of {list(need)}")]  # fmt: skip
    if name is None:
        return out
    for end in ("pickup", "dropoff"):
        share, n = _coord_share(root, name, f"{end}_longitude", f"{end}_latitude", MANHATTAN)
        out.append(_req(f"K2 {end} density inside the Manhattan box ≥ 50 %",
                        share is not None and share >= 0.5, f"{share} of {n} rows"))  # fmt: skip
    hours = _hour_profile(root, name, "pickup_datetime")
    nz = sum(h > 0 for h in hours)
    out.append(_req("K2 pickup hour-of-day profile covers all 24 hours", nz == 24,
                    f"counts per hour {hours}"))  # fmt: skip
    return [*out, *_nyc_pipeline_checks(root)]


def _nyc_pipeline_checks(root: Path) -> list[Check]:
    """Manifest state (Revision 4), when ``data/manifests/nyc-taxi.json`` exists. ``root`` is
    ``<repo>/data/raw/nyc-taxi``."""
    from robocoord.data import manifest, nyc

    data = root.parent.parent
    man_path, processed = data / "manifests" / "nyc-taxi.json", data / "processed" / "nyc-taxi"
    toml = data.parent / "configs" / "data" / "fidelity.toml"
    if not man_path.is_file():
        return []
    m = json.loads(man_path.read_text("utf-8"))
    diff = manifest.reproducible(m, root, processed)
    toml_sha = sha256(toml) if toml.is_file() else None
    lic = m.get("licence", {})
    archive = root / nyc.ARCHIVE
    return [
        _req("K2 manifest reproduces the raw and processed files", not diff,
             f"{len(m['raw_files'])} raw, {len(m['processed_files'])} processed; "
             f"differences {diff[:3]}"),
        _req("K2 manifest records the current fidelity.toml SHA-256",
             toml_sha is not None and m.get("fidelity_toml_sha256") == toml_sha,
             f"recorded {m.get('fidelity_toml_sha256')}; current {toml_sha}"),
        _req("K2 manifest records the competition source and terms (not CC0)",
             "Competition Rules" in str(lic.get("licence"))
             and "CC0" not in json.dumps(lic).replace("not CC0", ""),
             str(lic.get("licence"))),
        _req("K2 manifest records the archive's SHA-256",
             archive.is_file() and m["source"].get("archive_sha256") == sha256(archive),
             str(m["source"].get("archive_sha256"))),
    ]  # fmt: skip


def check_olist(root: Path, files: dict[str, Any]) -> list[Check]:
    out: list[Check] = []
    orders = _find_csv(files, ("order_id", "order_purchase_timestamp",
                               "order_estimated_delivery_date"))  # fmt: skip
    out.append(_req("K1 orders: purchase timestamp and estimated delivery date",
                    orders is not None, orders or "not found"))  # fmt: skip
    geo = _find_csv(files, ("geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng"))
    out.append(_req("K1 geolocation table (zip prefix → lat/lng)", geo is not None,
                    geo or "not found"))  # fmt: skip
    for label, cols in (("customer zip prefix", ("customer_id", "customer_zip_code_prefix")),
                        ("seller zip prefix", ("seller_id", "seller_zip_code_prefix")),
                        ("order items (order → seller)", ("order_id", "seller_id"))):  # fmt: skip
        hit = _find_csv(files, cols)
        out.append(_req(f"K1 {label}", hit is not None, hit or f"no CSV with {list(cols)}"))
    if orders is not None:
        slack: list[float] = []
        with (root / orders).open(newline="", encoding="utf-8", errors="replace") as f:
            for row in csv.DictReader(f):
                try:
                    a = datetime.fromisoformat(row["order_purchase_timestamp"])
                    b = datetime.fromisoformat(row["order_estimated_delivery_date"])
                except (ValueError, TypeError):
                    continue
                slack.append((b - a).total_seconds() / 86400)
        if slack:
            q = np.quantile(np.asarray(slack), [0.0, 1 / 3, 2 / 3, 1.0]).round(3).tolist()
            ok = q[1] < q[2]
            out.append(_req("K1 slack (estimated − purchase, days) has distinct terciles", ok,
                            f"n={len(slack)}, min/t1/t2/max = {q}"))  # fmt: skip
    if geo is not None:
        share, n = _coord_share(root, geo, "geolocation_lng", "geolocation_lat", SAO_PAULO)
        out.append(_req("K1 geolocation rows inside the São Paulo box (informative)", True,
                        f"{share} of {n} rows"))  # fmt: skip
    return out


def check_mazes(root: Path, files: dict[str, Any]) -> list[Check]:
    exts = Counter(Path(n).suffix.lower() for n in files)
    npys = [n for n in files if n.lower().endswith(".npy")]
    binary = [n for n in npys if set(files[n].get("npy", {}).get("distinct_values_first_50", [9]))
              <= {0, 1}]  # fmt: skip
    csvs = [n for n, i in files.items() if i.get("csv")]
    detail = f"extensions {dict(exts)}; binary .npy {len(binary)}/{len(npys)}; CSV {len(csvs)}"
    ok = bool(binary) or bool(csvs) or bool(exts.get(".txt")) or bool(exts.get(".map"))
    return [
        _req(
            "K3 an encoding convertible to occupancy grids (0/1 arrays, text or CSV)",
            ok,
            detail + ("" if ok else "; images need a decoder (Pillow not installed)"),
        ),
        *_maze_pipeline_checks(root),
    ]


def _maze_pipeline_checks(root: Path) -> list[Check]:
    """Planned files and manifest state (Revision 4), when the maze plan exists. ``root`` is
    ``<repo>/data/raw/mazes``; the plan and manifest are in ``<repo>/data/manifests``."""
    from robocoord.data import manifest, mazes

    data = root.parent.parent
    plan_path, man_path = data / "manifests" / "mazes_plan.json", data / "manifests" / "mazes.json"
    processed, toml = (
        data / "processed" / "mazes",
        data.parent / "configs" / "data" / "fidelity.toml",
    )
    if not plan_path.is_file():
        return []
    planned = json.loads(plan_path.read_text("utf-8"))["download_files"]
    valid, missing, invalid = 0, [], []
    for f in planned:
        path = root / f
        if not path.is_file():
            missing.append(f)
            continue
        try:
            mazes.convert(path)
            valid += 1
        except mazes.MazeFormatError:
            invalid.append(f)
    detail = f"{valid}/{len(planned)} valid; missing {missing[:3]}; invalid {invalid[:3]}"
    out = [_req("K3 every planned maze file present and valid", valid == len(planned), detail)]
    if not man_path.is_file():
        return [*out, _req("K3 manifest data/manifests/mazes.json exists", False, "missing")]
    m = json.loads(man_path.read_text("utf-8"))
    diff = manifest.reproducible(m, root, processed)
    out.append(_req("K3 manifest reproduces the raw and processed files", not diff,
                    f"{len(m['raw_files'])} raw, {len(m['processed_files'])} processed; "
                    f"differences {diff[:3]}"))  # fmt: skip
    toml_sha = sha256(toml) if toml.is_file() else None
    out.append(_req("K3 manifest records the current fidelity.toml SHA-256",
                    toml_sha is not None and m.get("fidelity_toml_sha256") == toml_sha,
                    f"recorded {m.get('fidelity_toml_sha256')}; current {toml_sha}"))  # fmt: skip
    sel, sel_path = m.get("selection") or {}, processed / "selection.json"
    sel_ok = (sel_path.is_file() and sel.get("sha256") == sha256(sel_path)
              and sel.get("plan_sha256") == sha256(plan_path))  # fmt: skip
    out.append(_req("K3 manifest records selection.json and the plan it came from", sel_ok,
                    f"selection {sel.get('sha256')}; plan {sel.get('plan_sha256')}"))  # fmt: skip
    return out


@dataclass(frozen=True)
class Candidate:
    key: str
    kaggle: str
    folder: str
    check: Callable[[Path, dict[str, Any]], list[Check]]
    #: fixed provenance / terms record; when set, ``dataset-metadata.json`` is ignored
    licence: dict[str, Any] | None = None
    status: str = "inspected; licence review pending"
    ignore: tuple[str, ...] = ()
    #: manifest file (under ``<data>/manifests``) whose ``licence.review`` sets the status
    review_manifest: str | None = None


def _nyc_licence() -> dict[str, Any]:
    from robocoord.data.nyc import NYC_SOURCE

    return {**NYC_SOURCE, "licenses": NYC_SOURCE["licence"], "metadata_file": None}


#: verdicts a recorded review may start with ("<VERDICT>. ..."); longest first
REVIEW_VERDICTS = ("PASS WITH CONDITIONS", "PASS", "UNRESOLVED", "FAIL")


def manifest_licence_review(manifest_path: Path) -> dict[str, Any]:
    """The human licence-review record of a dataset manifest (``licence.review``), for display.

    Never part of the technical PASS / FAIL. ``verdict`` is ``"pending"`` if the manifest is
    missing or unreadable, has no review, or its review starts with "pending"; the leading
    verdict if the review starts with one of :data:`REVIEW_VERDICTS`; otherwise
    ``"recorded (unrecognised wording)"``. The full review text is returned unchanged."""
    out: dict[str, Any] = {"manifest": manifest_path.as_posix(), "review": None}
    if not manifest_path.is_file():
        return {**out, "verdict": "pending", "note": "manifest not found"}
    try:
        lic = json.loads(manifest_path.read_text("utf-8")).get("licence") or {}
        review = lic.get("review") if isinstance(lic, dict) else None
    except (OSError, ValueError, AttributeError) as exc:
        return {**out, "verdict": "pending", "note": f"manifest unreadable: {exc}"}
    text = str(review or "")
    if not text or text.lower().startswith("pending"):
        verdict = "pending"
    else:
        verdict = next((v for v in REVIEW_VERDICTS if text.startswith(v)),
                       "recorded (unrecognised wording)")  # fmt: skip
    return {**out, "review": review, "verdict": verdict}


CANDIDATES: tuple[Candidate, ...] = (
    Candidate("K1", "olistbr/brazilian-ecommerce", "olist", check_olist),
    Candidate(
        "K2",
        "competition: nyc-taxi-trip-duration",
        "nyc-taxi",
        check_nyc,
        licence=_nyc_licence(),
        status="inspected; competition rules accepted by the student (statement, not an "
        "independent legal review)",
        ignore=("dataset-metadata.json",),
    ),
    Candidate("K3", "mexwell/maze-dataset", "mazes", check_mazes, review_manifest="mazes.json"),
)


# --------------------------------------------------------------------------- gate
def licence_of(root: Path) -> dict[str, Any]:
    meta = root / "dataset-metadata.json"
    if not meta.is_file():
        return {"metadata_file": None, "licenses": None,
                "note": "run `kaggle datasets metadata <owner/slug> -p <folder>`"}  # fmt: skip
    try:
        j = json.loads(meta.read_text("utf-8"))
    except (OSError, ValueError) as exc:
        return {"metadata_file": meta.name, "error": str(exc)}
    i = j.get("info", j)  # the Kaggle CLI nests the record under "info"
    owner = i.get("ownerUser") or i.get("ownerOrganization")
    slug = i.get("datasetSlug")
    return {"metadata_file": meta.name, "licenses": i.get("licenses"),
            "title": i.get("title"), "dataset_id": i.get("datasetId"),
            "ref": f"{owner}/{slug}" if owner and slug else slug,
            "sources": i.get("userSpecifiedSources")}  # fmt: skip


def inspect_dataset(root: Path, max_csv_rows: int | None = None,
                    ignore: Iterable[str] = ()) -> dict[str, Any]:  # fmt: skip
    """Every file (size, SHA-256); CSVs profiled, including CSV members of ``.zip`` archives
    (listed as ``<archive>!<member>``, read in place). Files named in ``ignore`` are listed with
    ``ignored = True`` and not inspected further."""
    files: dict[str, Any] = {}
    skip = set(ignore)
    for p in sorted(x for x in root.rglob("*") if x.is_file()):
        rel = p.relative_to(root).as_posix()
        info: dict[str, Any] = {"bytes": p.stat().st_size, "sha256": sha256(p)}
        if rel in skip:
            info["ignored"] = True
        elif p.suffix.lower() == ".csv":
            info["csv"] = profile_csv(p, max_csv_rows)
        elif p.suffix.lower() == ".npy" and sum(1 for k in files if k.endswith(".npy")) < 200:
            info["npy"] = profile_npy(p)
        elif p.suffix.lower() == ".zip" and zipfile.is_zipfile(p):
            with zipfile.ZipFile(p) as z:
                info["zip"] = {"members": z.namelist(), "crc_ok": z.testzip() is None}
                members = [m for m in z.infolist() if m.filename.lower().endswith(".csv")]
            for m in members:
                name = f"{rel}{ARCHIVE_SEP}{m.filename}"
                with open_text(root, name) as f:
                    files[name] = {"bytes": m.file_size, "sha256": None, "in_archive": rel,
                                   "csv": _profile_stream(f, max_csv_rows)}  # fmt: skip
        files[rel] = info
    return dict(sorted(files.items()))


def run_gate(raw: Path, only: Iterable[str] | None = None,
             max_csv_rows: int | None = None) -> dict[str, Any]:  # fmt: skip
    report: dict[str, Any] = {"gate": "06 §5.1", "datasets": {}}
    for cand in CANDIDATES:
        if only is not None and cand.key not in set(only):
            continue
        root = raw / cand.folder
        entry: dict[str, Any] = {"kaggle": cand.kaggle, "folder": root.as_posix()}
        if not root.is_dir():
            entry["status"] = "not downloaded"
            report["datasets"][cand.key] = entry
            continue
        files = inspect_dataset(root, max_csv_rows, cand.ignore)
        licence = cand.licence if cand.licence is not None else licence_of(root)
        if not set(files) - {"dataset-metadata.json"}:
            entry.update({"files": files, "licence": licence, "total_bytes": 0,
                          "requirements": [], "technical_pass": None,
                          "status": "metadata only; data files not downloaded"})  # fmt: skip
            report["datasets"][cand.key] = entry
            continue
        checks = cand.check(root, files)
        entry.update(
            {
                "files": files,
                "total_bytes": sum(f["bytes"] for f in files.values() if "in_archive" not in f),
                "licence": licence,
                "requirements": checks,
                "technical_pass": all(c["pass"] for c in checks),
                "status": cand.status,
            }
        )
        if cand.review_manifest is not None:
            rev = manifest_licence_review(raw.parent / "manifests" / cand.review_manifest)
            entry["licence_review"] = rev
            entry["status"] = (f"inspected; licence review {rev['verdict']} "
                               f"(from {rev['manifest']}, licence.review)")  # fmt: skip
        report["datasets"][cand.key] = entry
    return report


def _verdict(v: bool | None) -> str:
    return "not evaluated" if v is None else "PASS" if v else "FAIL"


def render_markdown(report: dict[str, Any]) -> str:
    lines = ["# Kaggle verification gate (06 §5.1): technical report", ""]
    for key, d in report["datasets"].items():
        lines += [f"## {key} · `{d['kaggle']}`", "", f"- folder: `{d['folder']}`",
                  f"- status: **{d['status']}**"]  # fmt: skip
        if "files" not in d:
            lines.append("")
            continue
        lic = d["licence"]
        label = ("licence / terms (fixed provenance record)" if lic.get("metadata_file") is None
                 and lic.get("licence") else "licence label (Kaggle metadata)")  # fmt: skip
        ignored = [n for n, i in d["files"].items() if i.get("ignored")]
        lines += [f"- {label}: {lic.get('licenses')}",
                  *([f"- licence review (manifest): {d['licence_review']['review']}"]
                    if d.get("licence_review") else []),
                  *([f"- source: {lic['source']} ({lic.get('url')})",
                     f"- rules acceptance: {lic.get('rules_acceptance')}"]
                    if lic.get("rules_acceptance") else []),
                  *([f"- ignored: {', '.join(ignored)}"] if ignored else []),
                  f"- files: {len(d['files'])}, total {d['total_bytes'] / 1e6:.1f} MB",
                  f"- technical requirements: **{_verdict(d['technical_pass'])}**",
                  "", "| requirement | result | detail |", "|---|---|---|"]  # fmt: skip
        for c in d["requirements"]:
            lines.append(f"| {c['requirement']} | {'pass' if c['pass'] else 'FAIL'} | "
                         f"{str(c['detail'])[:300]} |")  # fmt: skip
        csvs = {n: i["csv"] for n, i in d["files"].items() if "csv" in i}
        for name, info in csvs.items():
            lines += ["", f"**{name}**: {info['rows']} rows, {info['malformed_rows']} malformed",
                      "", "| column | type | missing | range |", "|---|---|---|---|"]  # fmt: skip
            for col, s in info["columns"].items():
                rng = (
                    f"{s.get('min')} … {s.get('max')}"
                    if "min" in s
                    else f"{s.get('first')} … {s.get('last')}"
                    if "first" in s
                    else ""
                )
                lines.append(f"| {col} | {s['type']} | {s['missing_rate']} | {rng} |")
        others = Counter(Path(n).suffix.lower() for n, i in d["files"].items()
                         if "csv" not in i and not i.get("ignored"))  # fmt: skip
        if others:
            lines += ["", f"Other files by extension: {dict(others)}"]
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Kaggle verification gate (read-only)")
    ap.add_argument("--raw", type=Path, default=Path("data/raw"))
    ap.add_argument("--out", type=Path, default=Path("results/data_gate"))
    ap.add_argument("--only", nargs="*", choices=[c.key for c in CANDIDATES])
    ap.add_argument("--max-csv-rows", type=int, default=None)
    a = ap.parse_args(argv)
    report = run_gate(a.raw, a.only, a.max_csv_rows)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "gate.json").write_text(json.dumps(report, indent=1, default=str), "utf-8")
    (a.out / "gate.md").write_text(render_markdown(report), "utf-8")
    for key, d in report["datasets"].items():
        verdict = d.get("technical_pass")
        print(
            f"{key}: {d['status']}"
            + ("" if verdict is None else f"; technical {'PASS' if verdict else 'FAIL'}")
        )
    print(f"report: {a.out / 'gate.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
