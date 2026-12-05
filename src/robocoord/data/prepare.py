"""Deterministic preprocessing (``06`` §4.1): ``python -m robocoord data prepare <dataset>``.

Implemented: **mazes (K3)**. NYC (K2) and Olist (K1) are blocked until their data files are
downloaded and pass the verification gate (Issue #7 step 1); asking for them raises.

Outputs (git-ignored except the manifest):

* ``data/processed/mazes/maps/<kind>/<stem>.map`` — every convertible maze in MovingAI format;
* ``data/processed/mazes/index.json`` — one entry per maze (dims, open / kept cells, failures);
* ``data/processed/mazes/selection.json`` — written only by ``select``: the seeded E1-maze /
  E7 subset for the requested sizes (D6: sizes are chosen from the files actually present);
* ``data/manifests/mazes.json`` (committed) — provenance: raw and processed SHA-256, licence
  label *as recorded by Kaggle* plus the human review status, parameters and statistics.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from robocoord.core.mapio import format_movingai
from robocoord.data import manifest, mazes

MAZE_SELECTION_SEED = 33_000  # E1-maze seed base (protocol §6)
LICENCE_REVIEW_PENDING = "pending: Kaggle metadata label only; terms not yet reviewed by a human"


def _licence(raw: Path) -> dict[str, Any]:
    meta = raw / "dataset-metadata.json"
    label = None
    if meta.is_file():
        info = json.loads(meta.read_text("utf-8"))
        label = info.get("info", info).get("licenses")
    return {"kaggle_metadata_label": label, "review": LICENCE_REVIEW_PENDING}


def _dump(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, indent=1) + "\n"


FIDELITY_TOML = Path("configs/data/fidelity.toml")


def prepare_mazes(
    raw: Path,
    processed: Path,
    manifest_path: Path | None,
    toml_path: Path = FIDELITY_TOML,
) -> dict[str, Any]:
    """Convert every ``maze*_dim*.txt`` below ``raw``. Deterministic: same raw files → same
    processed files and hashes (the manifest records no timestamps except the run date)."""
    files = sorted(raw.rglob("maze*_dim*.txt"), key=lambda p: p.as_posix())
    maps_dir = processed / "maps"
    entries: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    for f in files:
        rel = f.relative_to(raw).as_posix()
        try:
            grid, info = mazes.convert(f)
        except mazes.MazeFormatError as exc:
            failures.append({"file": rel, "error": str(exc)})
            continue
        out = maps_dir / info.kind / f"{f.stem}.map"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(format_movingai(grid), encoding="utf-8", newline="\n")
        entries.append({
            "file": rel, "map": out.relative_to(processed).as_posix(), "kind": info.kind,
            "index": info.index, "dim": info.dim, "side": info.rows, "open_cells": info.open_cells,
            "kept_cells": info.kept_cells, "kept_share": round(info.kept_share, 6),
        })  # fmt: skip
    index = {"format": 1, "mazes": entries, "failures": failures}
    processed.mkdir(parents=True, exist_ok=True)
    (processed / "index.json").write_text(_dump(index), encoding="utf-8", newline="\n")
    dims = Counter(e["dim"] for e in entries)
    stats = {
        "files_found": len(files),
        "converted": len(entries),
        "failed": len(failures),
        "by_kind": dict(sorted(Counter(e["kind"] for e in entries).items())),
        "dims": {str(k): v for k, v in sorted(dims.items(), key=lambda kv: (kv[0] is None, kv[0]))},
        "side_min": min((e["side"] for e in entries), default=None),
        "side_max": max((e["side"] for e in entries), default=None),
        "kept_share_min": min((e["kept_share"] for e in entries), default=None),
        "disconnected": sum(e["kept_share"] < 1 for e in entries),
    }
    if manifest_path is not None:
        m = manifest.build(
            "mazes",
            source={
                "kaggle": "mexwell/maze-dataset",
                "prepared": datetime.now(UTC).date().isoformat(),
            },
            licence=_licence(raw),
            raw_root=raw,
            processed_root=processed,
            parameters={"wall_value": 1, "first_row": "top", "largest_component": True},
            statistics=stats,
        )
        # Protocol Revision 4: every data manifest stores the frozen constants' SHA-256
        m["fidelity_toml_sha256"] = manifest.sha256_file(toml_path)
        manifest.write(m, manifest_path)
    return stats


def select_mazes(
    processed: Path, dims: Sequence[int], per_dim: int = 10, seed: int = MAZE_SELECTION_SEED
) -> dict[str, Any]:
    """Seeded subset per requested ``d``: half perfect, half imperfect where available (sorted by
    maze index, then ``Generator.choice`` without replacement keyed by ``(seed, d, kind)``)."""
    index = json.loads((processed / "index.json").read_text("utf-8"))
    by_dim: dict[str, Any] = {}
    shortfall: dict[str, int] = {}
    for d in dims:
        chosen: list[str] = []
        for k, kind in enumerate(("perfect", "imperfect")):
            pool = sorted(
                (e for e in index["mazes"] if e["dim"] == d and e["kind"] == kind),
                key=lambda e: (e["index"] if e["index"] is not None else -1, e["map"]),
            )
            want = per_dim // 2 + (per_dim % 2 if k == 0 else 0)
            rng = np.random.default_rng([seed, d, k])
            take: list[int] = (
                [int(i) for i in rng.choice(len(pool), size=min(want, len(pool)), replace=False)]
                if pool
                else []
            )
            chosen += [pool[i]["map"] for i in sorted(take)]
        if len(chosen) < per_dim:
            shortfall[str(d)] = per_dim - len(chosen)
        by_dim[str(2 * d + 1)] = chosen  # keyed by grid side = E1 "size"
    sel = {"format": 1, "seed": seed, "per_dim": per_dim, "dims": list(dims),
           "maps_by_side": by_dim, "shortfall": shortfall}  # fmt: skip
    (processed / "selection.json").write_text(_dump(sel), encoding="utf-8", newline="\n")
    return sel


# ------------------------------------------------------------------ selection from the listing
#: ``<kind>_maze/maze<index>_dim<d>.txt`` as listed by Kaggle (folder required: indices repeat
#: across the perfect and imperfect folders).
LISTING_RE = re.compile(r"\b(perfect|imperfect)_maze/maze(\d+)_dim(\d+)\.txt\b")
KINDS = ("perfect", "imperfect")  # k = 0, 1 in the selection key [seed, d, k]
EXPECTED_LISTING = {"perfect": 1_500, "imperfect": 1_500}  # dataset description


def parse_listing(paths: Sequence[Path]) -> dict[str, dict[int, list[int]]]:
    """``{kind: {d: sorted maze indices}}`` from one or more saved listing pages (any text
    format that contains the relative file names). Duplicates across pages are merged."""
    seen: set[tuple[str, int, int]] = set()
    for path in paths:
        for m in LISTING_RE.finditer(path.read_text("utf-8", errors="replace")):
            seen.add((m.group(1), int(m.group(2)), int(m.group(3))))
    out: dict[str, dict[int, list[int]]] = {k: {} for k in KINDS}
    for kind, idx, d in sorted(seen):
        out[kind].setdefault(d, []).append(idx)
    return {k: {d: sorted(v) for d, v in sorted(dd.items())} for k, dd in out.items()}


def maze_file(kind: str, index: int, d: int) -> str:
    return f"{kind}_maze/maze{index}_dim{d}.txt"


def _nearest_with(counts: dict[int, list[int]], d: int, want: int) -> int | None:
    """Nearest d' with at least ``want`` files (ties → the smaller d'); ``None`` if none."""
    ok = [x for x, v in counts.items() if len(v) >= want]
    return min(ok, key=lambda x: (abs(x - d), x)) if ok else None


def _pick(listing: dict[str, dict[int, list[int]]], d_req: int, kind: str, want: int,
          seed: int) -> dict[str, Any]:  # fmt: skip
    """One (requested d, kind) cell of the plan: the rule of protocol §9 (Revision 4)."""
    counts = listing[kind]
    avail_req = len(counts.get(d_req, []))
    d_act = d_req if avail_req >= want else _nearest_with(counts, d_req, want)
    if d_act is None:
        raise SystemExit(f"no d has {want} {kind} mazes in the listing")
    pool = counts[d_act]
    k = KINDS.index(kind)
    rng = np.random.default_rng([seed, d_act, k])
    take = sorted(int(i) for i in rng.choice(len(pool), size=want, replace=False))
    files = [maze_file(kind, pool[i], d_act) for i in take]
    return {"kind": kind, "requested_d": d_req, "requested_side": 2 * d_req + 1,
            "actual_d": d_act, "actual_side": 2 * d_act + 1,
            "available_at_requested_d": avail_req, "available_at_actual_d": len(pool),
            "substituted": d_act != d_req, "files": files}  # fmt: skip


def plan_mazes(listing_paths: Sequence[Path], toml_path: Path,
               allow_incomplete: bool = False) -> dict[str, Any]:  # fmt: skip
    """The download plan for E1-maze and the E7 maze pool, from the dataset's file listing and
    the frozen constants (``configs/data/fidelity.toml``, ``[mazes]``). Nothing is downloaded."""
    import tomllib

    raw_toml = toml_path.read_bytes()
    cfg = tomllib.loads(raw_toml.decode("utf-8"))["mazes"]
    listing = parse_listing(listing_paths)
    totals = {k: sum(len(v) for v in listing[k].values()) for k in KINDS}
    complete = totals == EXPECTED_LISTING
    if not complete and not allow_incomplete:
        raise SystemExit(f"listing incomplete: {totals}, expected {EXPECTED_LISTING}")
    seed = int(cfg["selection_seed"])
    e1 = [_pick(listing, d, kind, int(cfg["e1_per_kind"]), seed)
          for d in cfg["e1_requested_d"] for kind in KINDS]  # fmt: skip
    e7 = _pick(listing, int(cfg["e7_requested_d"]), str(cfg["e7_kind"]),
               int(cfg["e7_pool_size"]), seed)  # fmt: skip
    files = sorted({f for c in [*e1, e7] for f in c["files"]})
    return {
        "format": 1,
        "dataset": "mexwell/maze-dataset",
        "fidelity_toml_sha256": hashlib.sha256(raw_toml).hexdigest(),
        "listing": {"files": {pth.name: manifest.sha256_file(pth) for pth in listing_paths},
                    "totals": totals, "complete": complete,
                    "dims": {k: {str(d): len(v) for d, v in listing[k].items()} for k in KINDS}},
        "rule": {"seed": seed,
                 "key": "default_rng([seed, actual_d, k]), k = 0 perfect / 1 imperfect",
                 "fallback": cfg["fallback"]},
        "e1": e1,
        "e7": e7,
        "substitutions": [{"use": "E1" if c is not e7 else "E7", "kind": c["kind"],
                           "requested_d": c["requested_d"], "actual_d": c["actual_d"],
                           "available_at_requested_d": c["available_at_requested_d"]}
                          for c in [*e1, e7] if c["substituted"]],
        "download_files": files,
    }  # fmt: skip


#: PowerShell 5.1 script template (Windows). Kaggle CLI 2.2.x semantics, read from its source:
#: ``datasets download <ds> -f <dir>/<name> -p <dest>`` writes ``<dest>/<dir>/<name>`` (the folder
#: of the requested name is kept); a file the server sends compressed arrives as ``<name>.zip``
#: and ``--unzip`` writes the single member to ``<dest>/<dir>/<name>`` and deletes the archive;
#: the CLI exits 1 on HTTP/API errors (but 0 on Ctrl+C, so every file is validated afterwards).
_DOWNLOAD_PS1 = r"""# Generated by `robocoord data plan-mazes` (download_script): downloads ONLY the
# planned maze files (never the full dataset). Windows PowerShell 5.1. Run from anywhere:
#   powershell -ExecutionPolicy Bypass -File data\raw\mazes\download_selected.ps1
#
# Kaggle CLI: python -m kaggle from the student's separate environment (kaggle.exe is blocked by
# Application Control). Credentials are the student's own and are never read by this script.
#
# Per file: skip if the .txt exists and validates; otherwise download with --unzip --force, then
# require exit code 0, no leftover .zip, the .txt at the expected path, and validation
# (robocoord.data.mazes.convert: 0/1 values, (2d+1) x (2d+1) shape from the file name, an open
# cell). The first failure stops the script and names the file. Nothing is downloaded unless the
# plan file still has the approved SHA-256 and lists exactly these files.

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$Root    = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
$Kaggle  = Join-Path $env:USERPROFILE "kaggle-cli\Scripts\python.exe"
$Proj    = Join-Path $Root ".venv\Scripts\python.exe"
$Plan    = Join-Path $Root "data\manifests\mazes_plan.json"
$Dest    = Join-Path $Root "data\raw\mazes"
$Dataset = "__DATASET__"
$PlanSha = "__PLAN_SHA__"
$Files   = @(
__FILES__
)

foreach ($exe in @($Kaggle, $Proj)) {
    if (-not (Test-Path -LiteralPath $exe)) { throw "missing interpreter: $exe" }
}
$sha = (Get-FileHash -Algorithm SHA256 -LiteralPath $Plan).Hash.ToLower()
if ($sha -ne $PlanSha) {
    throw "plan file changed: SHA-256 $sha, approved $PlanSha. Nothing downloaded."
}
$planned = @((Get-Content -Raw -LiteralPath $Plan | ConvertFrom-Json).download_files)
if (($planned.Count -ne $Files.Count) -or (Compare-Object $planned $Files)) {
    throw "the plan's download_files differ from this script's list. Nothing downloaded."
}

$Check = "import sys; from pathlib import Path; from robocoord.data.mazes import convert; " +
         "convert(Path(sys.argv[1]))"
function Test-Maze([string]$Path) {
    $ErrorActionPreference = "Continue"   # a validation failure must return $false, not throw
    & $Proj -I -c $Check $Path *> $null
    return ($LASTEXITCODE -eq 0)
}

$n = $Files.Count; $i = 0; $got = 0; $skipped = 0
foreach ($f in $Files) {
    $i++
    $target = Join-Path $Dest ($f -replace "/", "\")
    $zip = "$target.zip"
    if (Test-Path -LiteralPath $target) {
        if (Test-Maze $target) {
            Write-Host "[$i/$n] skip, present and valid: $f"; $skipped++; continue
        }
        Write-Host "[$i/$n] present but INVALID, downloading again: $f"
        Remove-Item -LiteralPath $target
    }
    if (Test-Path -LiteralPath $zip) { Remove-Item -LiteralPath $zip }
    Write-Host "[$i/$n] downloading: $f"
    $ErrorActionPreference = "Continue"   # Kaggle's stderr text must not abort before the checks
    & $Kaggle -m kaggle datasets download $Dataset -f $f -p $Dest --unzip --force
    $code = $LASTEXITCODE
    $ErrorActionPreference = "Stop"
    if ($code -ne 0) { throw "DOWNLOAD FAILED (kaggle exit code $code): $f" }
    if (Test-Path -LiteralPath $zip) { throw "DOWNLOAD FAILED (zip not extracted, $zip): $f" }
    if (-not (Test-Path -LiteralPath $target)) { throw "DOWNLOAD FAILED (no file at $target): $f" }
    if (-not (Test-Maze $target)) { throw "DOWNLOAD FAILED (file does not validate): $f" }
    $got++
}

$bad = @($Files | Where-Object { -not (Test-Maze (Join-Path $Dest ($_ -replace "/", "\"))) })
if ($bad.Count -gt 0) { throw "final check failed for $($bad.Count) file(s): $($bad -join ', ')" }
Write-Host "OK: all $n planned files present and valid ($got downloaded, $skipped already present)."
Write-Host "Next: .venv\Scripts\python.exe -m robocoord data prepare mazes"
Write-Host ("      .venv\Scripts\python.exe -m robocoord data select-mazes --plan " +
           "data\manifests\mazes_plan.json")
"""


def download_script(plan: dict[str, Any], plan_sha256: str) -> str:
    """The Windows download script for exactly ``plan["download_files"]`` (the student runs it).
    ``plan_sha256`` is the SHA-256 of the plan file the script must find unchanged."""
    files = ",\n".join(f'    "{f}"' for f in plan["download_files"])
    return (_DOWNLOAD_PS1.replace("__DATASET__", plan["dataset"])
            .replace("__PLAN_SHA__", plan_sha256).replace("__FILES__", files))  # fmt: skip


def record_selection(
    manifest_path: Path,
    processed: Path,
    plan_path: Path,
    toml_path: Path = FIDELITY_TOML,
) -> dict[str, Any]:
    """Bring ``selection.json`` under the maze manifest after ``select-mazes --plan``.

    Refuses if any processed file other than ``selection.json`` differs from the manifest (a
    selection run must not mask a changed map). Then refreshes ``processed_files`` (which now
    include ``selection.json``) and records the selection's and the plan's SHA-256. No cycle:
    the manifest and the plan live in ``data/manifests``, outside the hashed trees. Also records
    the frozen constants' hash (Revision 4) if the manifest predates that field."""
    m: dict[str, Any] = json.loads(manifest_path.read_text("utf-8"))
    now = manifest.hash_tree(processed)
    stored = m["processed_files"]
    changed = sorted(
        k for k in set(stored) | set(now)
        if k != "selection.json" and stored.get(k) != now.get(k)
    )  # fmt: skip
    if changed:
        raise SystemExit(f"processed files differ from the manifest: {changed[:5]}")
    m["processed_files"] = now
    m["selection"] = {
        "file": "selection.json",
        "sha256": now["selection.json"],
        "plan_file": plan_path.as_posix(),
        "plan_sha256": manifest.sha256_file(plan_path),
    }
    m.setdefault("fidelity_toml_sha256", manifest.sha256_file(toml_path))
    manifest.write(m, manifest_path)
    return m


def selection_from_plan(processed: Path, plan: dict[str, Any]) -> dict[str, Any]:
    """``selection.json`` for E1-maze (keyed by the **requested** grid side, the E1 factor) and
    the E7 pool, after the planned files were downloaded and converted. Refuses if a planned
    file is missing from ``index.json``. Requested and actual d are kept per entry."""
    index = json.loads((processed / "index.json").read_text("utf-8"))
    by_file = {e["file"]: e for e in index["mazes"]}
    missing = [f for f in plan["download_files"] if f not in by_file]
    if missing:
        raise SystemExit(f"{len(missing)} planned maze files are not converted: {missing[:5]}")
    maps: dict[str, list[str]] = {}
    details: dict[str, list[dict[str, Any]]] = {}
    for cell in plan["e1"]:
        key = str(cell["requested_side"])
        for f in cell["files"]:
            maps.setdefault(key, []).append(by_file[f]["map"])
            details.setdefault(key, []).append(
                {
                    "file": f,
                    "map": by_file[f]["map"],
                    "kind": cell["kind"],
                    "requested_d": cell["requested_d"],
                    "actual_d": cell["actual_d"],
                    "actual_side": by_file[f]["side"],
                    "kept_share": by_file[f]["kept_share"],
                }
            )
    e7 = plan["e7"]
    sel = {"format": 2, "seed": plan["rule"]["seed"], "maps_by_side": maps, "details": details,
           "e7_pool": [by_file[f]["map"] for f in e7["files"]],
           "e7": {k: e7[k] for k in ("kind", "requested_d", "actual_d", "substituted")},
           "substitutions": plan["substitutions"]}  # fmt: skip
    (processed / "selection.json").write_text(_dump(sel), encoding="utf-8", newline="\n")
    return sel


BLOCKED = {
    "olist": "K1 Olist is dropped from the current scope (protocol Revision 4, A10)",
}


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="robocoord data")
    sub = ap.add_subparsers(dest="action", required=True)
    pr = sub.add_parser("prepare", help="deterministic preprocessing of one dataset")
    pr.add_argument("dataset", choices=["mazes", "nyc-taxi", "olist"])
    pr.add_argument("--raw", type=Path, default=Path("data/raw"))
    pr.add_argument("--processed", type=Path, default=Path("data/processed"))
    pr.add_argument("--manifests", type=Path, default=Path("data/manifests"))
    pr.add_argument("--toml", type=Path, default=FIDELITY_TOML)
    se = sub.add_parser("select-mazes", help="seeded maze subset for E1-maze / E7 (D6)")
    grp = se.add_mutually_exclusive_group(required=True)
    grp.add_argument("--dims", type=int, nargs="+")
    grp.add_argument("--plan", type=Path, help="data/manifests/mazes_plan.json (Revision 4)")
    se.add_argument("--per-dim", type=int, default=10)
    se.add_argument("--processed", type=Path, default=Path("data/processed"))
    se.add_argument("--manifests", type=Path, default=Path("data/manifests"))
    se.add_argument("--toml", type=Path, default=FIDELITY_TOML)
    fi = sub.add_parser("fidelity", help="K2 fidelity check over scenario seeds 0-9 999 (§7.5)")
    fi.add_argument("dataset", choices=["nyc-taxi"])
    fi.add_argument("--processed", type=Path, default=Path("data/processed"))
    fi.add_argument("--manifests", type=Path, default=Path("data/manifests"))
    fi.add_argument("--toml", type=Path, default=FIDELITY_TOML)
    fi.add_argument("--workers", type=int, default=10)
    fi.add_argument("--out", type=Path, default=Path("results/data_fidelity/nyc-taxi"))
    pl = sub.add_parser("plan-mazes", help="download plan from the Kaggle file listing")
    pl.add_argument("--listing", type=Path, required=True, help="folder of saved listing pages")
    pl.add_argument("--toml", type=Path, default=Path("configs/data/fidelity.toml"))
    pl.add_argument("--out", type=Path, default=Path("data/manifests/mazes_plan.json"))
    pl.add_argument("--script", type=Path, default=Path("data/raw/mazes/download_selected.ps1"))
    pl.add_argument("--allow-incomplete", action="store_true")
    a = ap.parse_args(argv)
    if a.action == "plan-mazes":
        pages = sorted(p for p in a.listing.iterdir() if p.is_file())
        plan = plan_mazes(pages, a.toml, a.allow_incomplete)
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(_dump(plan), encoding="utf-8", newline="\n")
        a.script.parent.mkdir(parents=True, exist_ok=True)
        sha = manifest.sha256_file(a.out)
        a.script.write_text(download_script(plan, sha), encoding="utf-8", newline="\r\n")
        print(json.dumps({"files": len(plan["download_files"]), "totals": plan["listing"]["totals"],
                          "substitutions": plan["substitutions"]}))  # fmt: skip
        return 0
    if a.action == "select-mazes":
        if a.plan is not None:
            sel = selection_from_plan(a.processed / "mazes",
                                      json.loads(a.plan.read_text("utf-8")))  # fmt: skip
            man_path = a.manifests / "mazes.json"
            if not man_path.is_file():
                raise SystemExit(f"{man_path} missing: run `data prepare mazes` first")
            m = record_selection(man_path, a.processed / "mazes", a.plan, a.toml)
            print(json.dumps({"sides": list(sel["maps_by_side"]),
                              "substitutions": sel["substitutions"],
                              "manifest_selection_sha256": m["selection"]["sha256"]}))  # fmt: skip
            return 0
        sel = select_mazes(a.processed / "mazes", a.dims, a.per_dim)
        print(json.dumps({"sides": list(sel["maps_by_side"]), "shortfall": sel["shortfall"]}))
        return 0
    if a.action == "fidelity":
        from robocoord.data import nyc

        res = nyc.run_fidelity(a.processed / "nyc-taxi", a.manifests / "nyc-taxi.json", a.toml,
                               workers=a.workers)  # fmt: skip
        detail = res.pop("detail")  # per-hour / per-block shares: derived data, kept local
        # outside the manifest's processed tree (written after the manifest; git-ignored)
        det_dir = a.processed / "nyc-taxi-fidelity"
        det_dir.mkdir(parents=True, exist_ok=True)
        (det_dir / "detail.json").write_text(_dump(detail), encoding="utf-8", newline="\n")
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "fidelity.json").write_text(_dump(res), encoding="utf-8", newline="\n")
        (a.out / "fidelity.md").write_text(nyc.render_fidelity(res), encoding="utf-8",
                                           newline="\n")  # fmt: skip
        print(json.dumps({k: res[k] for k in ("arrival", "spatial", "N_rel", "N_task",
                                               "dropped_tasks")}, default=str))  # fmt: skip
        return 0
    if a.dataset in BLOCKED:
        raise SystemExit(BLOCKED[a.dataset])
    if a.dataset == "nyc-taxi":
        from robocoord.data import nyc

        stats = nyc.prepare_nyc(a.raw / "nyc-taxi", a.processed / "nyc-taxi",
                                a.manifests / "nyc-taxi.json", a.toml)  # fmt: skip
        print(json.dumps(stats, default=str))
        return 0
    stats = prepare_mazes(a.raw / "mazes", a.processed / "mazes", a.manifests / "mazes.json",
                          a.toml)  # fmt: skip
    print(json.dumps(stats))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
