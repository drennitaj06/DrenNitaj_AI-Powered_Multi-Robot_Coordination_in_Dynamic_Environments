"""Verification gate (Issue #7): synthetic, invented rows in each candidate's expected schema."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from robocoord.data import gate

FIXTURE_MAZES = Path(__file__).resolve().parents[2] / "fixtures" / "data" / "mazes"


def _csv(path: Path, header: list[str], rows: list[list[object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [",".join(header)] + [",".join(str(v) for v in r) for r in rows]
    path.write_text("\n".join(lines) + "\n", "utf-8")


def _nyc(root: Path, inside: bool = True) -> None:
    lon, lat = (-73.98, 40.75) if inside else (-73.70, 40.60)
    rows = [[f"id{h}", f"2016-03-01 {h:02d}:05:00", f"2016-03-01 {h:02d}:25:00",
             lon, lat, lon + 0.01, lat + 0.01] for h in range(24)]  # fmt: skip
    _csv(root / "nyc-taxi" / "train.csv",
         ["id", "pickup_datetime", "dropoff_datetime", "pickup_longitude", "pickup_latitude",
          "dropoff_longitude", "dropoff_latitude"], rows)  # fmt: skip


def test_column_stats_types_missing_and_ranges() -> None:
    s = gate.ColumnStats("x")
    for v in ["1", "2", "", "3.5", "NA"]:
        s.add(v)
    out = s.summary()
    assert out["type"] == "float"
    assert out["missing_rate"] == 0.4
    assert (out["min"], out["max"]) == (1.0, 3.5)
    t = gate.ColumnStats("t")
    for v in ["2017-01-02 10:00:00", "2016-05-01 00:00:00", "abc"]:
        t.add(v)
    ts = t.summary()
    assert ts["type"] == "datetime"
    assert ts["first"] == "2016-05-01 00:00:00"


def test_not_downloaded_is_reported_not_failed(tmp_path: Path) -> None:
    rep = gate.run_gate(tmp_path)
    assert {d["status"] for d in rep["datasets"].values()} == {"not downloaded"}


def test_nyc_passes_and_records_hashes_and_licence(tmp_path: Path) -> None:
    _nyc(tmp_path)
    (tmp_path / "nyc-taxi" / "dataset-metadata.json").write_text(
        json.dumps(
            {
                "info": {
                    "title": "t",
                    "datasetSlug": "s",
                    "ownerUser": "o",
                    "licenses": [{"name": "CC0-1.0"}],
                }
            }
        ),
        "utf-8",
    )
    d = gate.run_gate(tmp_path, only=["K2"])["datasets"]["K2"]
    assert d["technical_pass"], d["requirements"]
    # Revision 4 (A11): the competition's terms, never the metadata file's label
    assert "Competition Rules" in d["licence"]["licence"]
    assert d["files"]["dataset-metadata.json"]["ignored"] is True
    assert len(d["files"]["train.csv"]["sha256"]) == 64
    assert d["files"]["train.csv"]["csv"]["rows"] == 24
    assert "not an independent legal review" in d["status"]  # never declared integrated


def test_nyc_fails_outside_region_and_on_missing_columns(tmp_path: Path) -> None:
    _nyc(tmp_path, inside=False)
    d = gate.run_gate(tmp_path, only=["K2"])["datasets"]["K2"]
    assert not d["technical_pass"]
    _csv(tmp_path / "x" / "nyc-taxi" / "train.csv", ["id", "pickup_datetime"], [["a", "2016"]])
    d2 = gate.run_gate(tmp_path / "x", only=["K2"])["datasets"]["K2"]
    assert d2["requirements"][0]["pass"] is False


def test_olist_slack_terciles(tmp_path: Path) -> None:
    root = tmp_path / "olist"
    orders = [[f"o{i}", f"c{i}", f"2017-01-{1 + i % 9:02d} 10:00:00",
               f"2017-02-{1 + i % 27:02d} 00:00:00"] for i in range(30)]  # fmt: skip
    _csv(root / "olist_orders_dataset.csv",
         ["order_id", "customer_id", "order_purchase_timestamp", "order_estimated_delivery_date"],
         orders)  # fmt: skip
    _csv(
        root / "geo.csv",
        ["geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng"],
        [[1000, -23.55, -46.63]],
    )
    _csv(root / "cust.csv", ["customer_id", "customer_zip_code_prefix"], [["c0", 1000]])
    _csv(root / "sell.csv", ["seller_id", "seller_zip_code_prefix"], [["s0", 1000]])
    _csv(root / "items.csv", ["order_id", "seller_id"], [["o0", "s0"]])
    d = gate.run_gate(tmp_path, only=["K1"])["datasets"]["K1"]
    assert d["technical_pass"], d["requirements"]


def test_mazes_binary_npy_is_grid_convertible(tmp_path: Path) -> None:
    root = tmp_path / "mazes"
    root.mkdir()
    np.save(root / "m0.npy", np.array([[1, 1, 1], [1, 0, 1], [1, 1, 1]], dtype=np.uint8))
    d = gate.run_gate(tmp_path, only=["K3"])["datasets"]["K3"]
    assert d["technical_pass"]
    assert d["files"]["m0.npy"]["npy"]["shape"] == [3, 3]


def test_cli_writes_reports(tmp_path: Path) -> None:
    _nyc(tmp_path / "raw")
    assert gate.main(["--raw", str(tmp_path / "raw"), "--out", str(tmp_path / "out")]) == 0
    md = (tmp_path / "out" / "gate.md").read_text("utf-8")
    assert "K2" in md and "PASS" in md
    assert (
        json.loads((tmp_path / "out" / "gate.json").read_text("utf-8"))["datasets"]["K3"]["status"]
        == "not downloaded"
    )


def test_metadata_only_is_not_a_schema_failure(tmp_path: Path) -> None:
    (tmp_path / "olist").mkdir()
    (tmp_path / "olist" / "dataset-metadata.json").write_text(
        json.dumps({"info": {"licenses": [{"name": "CC-BY-NC-SA-4.0"}]}}), "utf-8"
    )
    d = gate.run_gate(tmp_path, only=["K1"])["datasets"]["K1"]
    assert d["technical_pass"] is None
    assert d["status"] == "metadata only; data files not downloaded"
    assert d["licence"]["licenses"] == [{"name": "CC-BY-NC-SA-4.0"}]
    assert "not evaluated" in gate.render_markdown({"datasets": {"K1": d}})


def _maze_raw(tmp_path: Path, review: str | None = None, manifest: bool = True) -> Path:
    """``<tmp>/data/raw/mazes`` with the synthetic maze fixtures and, optionally, a minimal
    ``<tmp>/data/manifests/mazes.json`` holding only ``licence.review`` (no plan, so the manifest
    pipeline checks do not run)."""
    raw = tmp_path / "data" / "raw"
    shutil.copytree(FIXTURE_MAZES, raw / "mazes")
    if manifest:
        man = raw.parent / "manifests" / "mazes.json"
        man.parent.mkdir(parents=True)
        man.write_text(json.dumps({"licence": {"review": review}}), "utf-8")
    return raw


@pytest.mark.parametrize(("review", "verdict"), [
    ("pending: Kaggle metadata label only; terms not yet reviewed by a human", "pending"),
    (None, "pending"),
    ("PASS WITH CONDITIONS. Evidence review ...", "PASS WITH CONDITIONS"),
    ("PASS. Terms permit the use.", "PASS"),
    ("FAIL. Terms forbid the use.", "FAIL"),
    ("looked at it", "recorded (unrecognised wording)"),
])  # fmt: skip
def test_k3_licence_status_is_read_from_the_manifest(tmp_path: Path, review: str | None,
                                                      verdict: str) -> None:  # fmt: skip
    raw = _maze_raw(tmp_path, review)
    d = gate.run_gate(raw, only=["K3"])["datasets"]["K3"]
    assert d["licence_review"]["verdict"] == verdict
    assert d["licence_review"]["review"] == review
    man = (raw.parent / "manifests" / "mazes.json").as_posix()
    assert d["status"] == f"inspected; licence review {verdict} (from {man}, licence.review)"
    assert d["technical_pass"] is True  # the review never enters the technical result


def test_k3_review_never_changes_the_technical_result(tmp_path: Path) -> None:
    none = gate.run_gate(_maze_raw(tmp_path / "a", manifest=False), only=["K3"])["datasets"]["K3"]
    done = gate.run_gate(_maze_raw(tmp_path / "b", "PASS WITH CONDITIONS. x"),
                         only=["K3"])["datasets"]["K3"]  # fmt: skip
    assert none["licence_review"]["verdict"] == "pending"
    assert none["licence_review"]["note"] == "manifest not found"
    assert done["licence_review"]["verdict"] == "PASS WITH CONDITIONS"
    assert none["requirements"] == done["requirements"]
    assert none["technical_pass"] is True and done["technical_pass"] is True
    md = gate.render_markdown({"datasets": {"K3": done}})
    assert "licence review (manifest): PASS WITH CONDITIONS. x" in md
    assert "technical requirements: **PASS**" in md
