"""Maze download plan from the Kaggle file listing (protocol Revision 4, §9): seeded selection,
recorded nearest-d fallback, only planned files downloaded, plan-based ``selection.json``."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from robocoord.data import prepare

ROOT = Path(__file__).resolve().parents[3]
FIX = ROOT / "tests" / "fixtures" / "data" / "mazes"

TOML = """
[mazes]
selection_seed = 33000
e1_requested_d = [2, 4]
e1_per_kind = 2
fallback = "nearest d with >= per_kind files of that kind; ties -> smaller d; recorded"
e7_kind = "imperfect"
e7_requested_d = 3
e7_pool_size = 2
e7_map_rng_tag = "issue7-maze-map"
"""


def _listing(tmp_path: Path, rows: list[tuple[str, int, int]], pages: int = 2) -> list[Path]:
    """Kaggle-CLI-like pages (name, size, date columns), split over ``pages`` files."""
    paths = []
    for p in range(pages):
        body = ["Next Page Token = abc" if p < pages - 1 else "", "name  size  creationDate"]
        body += [f"{k}_maze/maze{i}_dim{d}.txt  2KB  2024-01-01"
                 for j, (k, i, d) in enumerate(rows) if j % pages == p]  # fmt: skip
        path = tmp_path / f"page_{p}.txt"
        path.write_text("\n".join(body), "utf-8")
        paths.append(path)
    return paths


ROWS = (
    [("perfect", i, 2) for i in (0, 1, 2)]
    + [("imperfect", i, 2) for i in (10, 11)]
    + [("perfect", i, 4) for i in (3, 4)]
    + [("imperfect", 12, 4)]  # only 1 imperfect at d = 4 → fallback needed
    + [("imperfect", i, 5) for i in (13, 14, 15)]
    + [("imperfect", i, 3) for i in (16, 17)]
)


def _toml(tmp_path: Path) -> Path:
    t = tmp_path / "fidelity.toml"
    t.write_text(TOML, "utf-8")
    return t


def test_parse_listing_needs_folder_and_merges_pages(tmp_path: Path) -> None:
    pages = _listing(tmp_path, ROWS)
    lst = prepare.parse_listing([*pages, pages[0]])  # duplicate page merged
    assert lst["perfect"] == {2: [0, 1, 2], 4: [3, 4]}
    assert lst["imperfect"][5] == [13, 14, 15]
    bare = tmp_path / "bare.txt"
    bare.write_text("maze1_dim2.txt\n", "utf-8")  # no folder → kind unknown → ignored
    assert prepare.parse_listing([bare]) == {"perfect": {}, "imperfect": {}}


def test_plan_records_substitution_and_requested_vs_actual(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="incomplete"):
        prepare.plan_mazes(_listing(tmp_path, ROWS), _toml(tmp_path))
    plan = prepare.plan_mazes(_listing(tmp_path, ROWS), _toml(tmp_path), allow_incomplete=True)
    assert plan["listing"]["complete"] is False
    cells = {(c["requested_d"], c["kind"]): c for c in plan["e1"]}
    exact = cells[(2, "perfect")]
    assert exact["actual_d"] == 2 and not exact["substituted"] and len(exact["files"]) == 2
    sub = cells[(4, "imperfect")]
    # d = 4 has 1 imperfect file; nearest with >= 2 are d = 3 and 5 (tie → smaller d = 3)
    assert sub["substituted"] and sub["actual_d"] == 3 and sub["available_at_requested_d"] == 1
    assert sub["requested_side"] == 9 and sub["actual_side"] == 7
    assert {"use": "E1", "kind": "imperfect", "requested_d": 4, "actual_d": 3,
            "available_at_requested_d": 1} in plan["substitutions"]  # fmt: skip
    assert plan["e7"]["actual_d"] == 3 and len(plan["e7"]["files"]) == 2
    assert plan["download_files"] == sorted(set(plan["download_files"]))
    every = {f for c in [*plan["e1"], plan["e7"]] for f in c["files"]}
    assert set(plan["download_files"]) == every  # only planned files are downloaded
    again = prepare.plan_mazes(_listing(tmp_path, ROWS), _toml(tmp_path), allow_incomplete=True)
    assert again["e1"] == plan["e1"] and again["e7"] == plan["e7"]  # deterministic


def test_download_script_lists_only_planned_files(tmp_path: Path) -> None:
    plan = prepare.plan_mazes(_listing(tmp_path, ROWS), _toml(tmp_path), allow_incomplete=True)
    script = prepare.download_script(plan, "ab" * 32)
    listed = [ln.strip().strip(",").strip('"') for ln in script.splitlines()
              if ln.strip().startswith('"') and "_maze/maze" in ln]  # fmt: skip
    assert listed == plan["download_files"]  # exactly the plan, in order, once each
    assert f'$PlanSha = "{"ab" * 32}"' in script and '$Dataset = "mexwell/maze-dataset"' in script
    # Kaggle CLI 2.2.x: -p is the dataset root (the requested folder is kept), --unzip unwraps
    # server-compressed files; python -m kaggle, never kaggle.exe
    assert "& $Kaggle -m kaggle datasets download $Dataset -f $f -p $Dest --unzip --force" in script
    assert r"kaggle-cli\Scripts\python.exe" in script
    code = "\n".join(ln for ln in script.splitlines() if not ln.lstrip().startswith("#"))
    assert "kaggle.exe" not in code  # only mentioned in comments
    for check in ("kaggle exit code", "zip not extracted", "no file at", "does not validate",
                  "plan file changed", "final check failed"):  # fmt: skip
        assert check in script


def test_plan_matches_processed_selection_rule_without_substitution(tmp_path: Path) -> None:
    """With no substitution the plan picks exactly what ``select_mazes`` picks for that d."""
    rows = [("perfect", 0, 2), ("imperfect", 7, 2)]
    t = tmp_path / "t.toml"
    t.write_text(TOML.replace("e1_requested_d = [2, 4]", "e1_requested_d = [2]")
                 .replace("e1_per_kind = 2", "e1_per_kind = 1")
                 .replace("e7_requested_d = 3", "e7_requested_d = 2")
                 .replace("e7_pool_size = 2", "e7_pool_size = 1"), "utf-8")  # fmt: skip
    plan = prepare.plan_mazes(_listing(tmp_path, rows, pages=1), t, allow_incomplete=True)
    raw, proc = tmp_path / "raw", tmp_path / "proc"
    shutil.copytree(FIX, raw)
    prepare.prepare_mazes(raw, proc, None)
    sel = prepare.selection_from_plan(proc, plan)
    assert (
        sel["maps_by_side"]["5"] == prepare.select_mazes(proc, [2], per_dim=2)["maps_by_side"]["5"]
    )
    assert sel["details"]["5"][0]["requested_d"] == 2 and sel["details"]["5"][0]["actual_d"] == 2
    assert sel["e7_pool"] == ["maps/imperfect/maze7_dim2.map"] and sel["substitutions"] == []


def test_selection_from_plan_refuses_missing_files(tmp_path: Path) -> None:
    plan = prepare.plan_mazes(_listing(tmp_path, ROWS), _toml(tmp_path), allow_incomplete=True)
    raw, proc = tmp_path / "raw", tmp_path / "proc"
    shutil.copytree(FIX, raw)
    prepare.prepare_mazes(raw, proc, None)
    with pytest.raises(SystemExit, match="not converted"):
        prepare.selection_from_plan(proc, plan)


def test_cli_plan_mazes_writes_plan_and_script(tmp_path: Path) -> None:
    listing = tmp_path / "listing"
    listing.mkdir()
    _listing(listing, ROWS)
    out, script = tmp_path / "plan.json", tmp_path / "dl.ps1"
    assert prepare.main(["plan-mazes", "--listing", str(listing), "--toml", str(_toml(tmp_path)),
                         "--out", str(out), "--script", str(script),
                         "--allow-incomplete"]) == 0  # fmt: skip
    plan = json.loads(out.read_text("utf-8"))
    text = script.read_bytes().decode("utf-8")
    assert plan["fidelity_toml_sha256"] and "\r\n" in text  # Windows line endings
    assert f'$PlanSha = "{prepare.manifest.sha256_file(out)}"' in text
    assert all(f'"{f}"' in text for f in plan["download_files"])


def test_frozen_toml_requests_the_approved_sizes() -> None:
    import tomllib

    cfg = tomllib.loads((ROOT / "configs" / "data" / "fidelity.toml").read_text("utf-8"))
    assert cfg["mazes"]["e1_requested_d"] == [10, 15, 31, 63, 100]
    assert cfg["mazes"]["e1_per_kind"] == 5 and cfg["mazes"]["selection_seed"] == 33_000
    assert cfg["mazes"]["e7_kind"] == "imperfect" and cfg["mazes"]["e7_requested_d"] == 21
    assert cfg["generator"]["arrival_rule"] == "bernoulli" and cfg["generator"]["cap_guard"]
