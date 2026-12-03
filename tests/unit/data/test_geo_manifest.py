"""Projection, clipping, cell mapping, snapping and manifest reproducibility (Issue #7)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from robocoord.core.grid import OccupancyGrid
from robocoord.data import geo, manifest


def test_projection_scale_and_origin() -> None:
    x, y = geo.project(np.array([0.0, 1.0]), np.array([0.0, 1.0]), 0.0, 0.0)
    one_degree = geo.EARTH_RADIUS_M * np.pi / 180
    assert x[0] == 0 and y[0] == 0
    assert x[1] == pytest.approx(one_degree) and y[1] == pytest.approx(one_degree)
    x60, _ = geo.project(np.array([1.0]), np.array([60.0]), 0.0, 60.0)
    assert x60[0] == pytest.approx(one_degree * 0.5)  # cos 60° shrinks longitude


def test_clip_box_percentiles_and_aspect() -> None:
    v = np.arange(101, dtype=float)
    box = geo.clip_box(v, 2 * v)
    assert (box.x_lo, box.x_hi, box.y_lo, box.y_hi) == (1.0, 99.0, 2.0, 198.0)
    assert box.aspect == pytest.approx(0.5)
    assert box.contains(np.array([0.0, 50.0]), np.array([100.0, 100.0])).tolist() == [False, True]
    with pytest.raises(ValueError):
        geo.Box(1, 1, 0, 2)


@given(st.lists(st.tuples(st.floats(0, 1), st.floats(0, 1)), min_size=1, max_size=50))
def test_to_cells_stays_in_bounds(points: list[tuple[float, float]]) -> None:
    x = np.array([p[0] for p in points])
    y = np.array([p[1] for p in points])
    cx, cy = geo.to_cells(x, y, geo.Box(0, 1, 0, 1), 32, 16)
    assert cx.min() >= 0 and cx.max() <= 31 and cy.min() >= 0 and cy.max() <= 15


def test_to_cells_maps_edges_and_rejects_outside_points() -> None:
    cx, cy = geo.to_cells(np.array([0.0, 0.5, 1.0]), np.array([0.0, 0.5, 1.0]),
                          geo.Box(0, 1, 0, 1), 4, 4)  # fmt: skip
    assert cx.tolist() == [0, 2, 3] and cy.tolist() == [0, 2, 3]
    with pytest.raises(ValueError):
        geo.to_cells(np.array([2.0]), np.array([0.5]), geo.Box(0, 1, 0, 1), 4, 4)


def test_snap_to_nearest_free_cell() -> None:
    g = OccupancyGrid.from_rows(["@@@.", "@@@.", "@@@."])  # top row first; x = 3 free
    cell, d = geo.snap(g, (1, 1))
    assert (cell, d) == ((3, 1), 2)
    assert geo.snap(g, (3, 0)) == ((3, 0), 0)
    with pytest.raises(ValueError):
        geo.snap(OccupancyGrid.from_rows(["@@", "@@"]), (0, 0))


def test_manifest_is_canonical_and_detects_changes(tmp_path: Path) -> None:
    raw, proc = tmp_path / "raw", tmp_path / "proc"
    (raw / "sub").mkdir(parents=True)
    proc.mkdir()
    (raw / "sub" / "a.csv").write_text("x\n1\n", "utf-8")
    (proc / "od.npz").write_bytes(b"\x00\x01")
    m = manifest.build("k2", source={"kaggle": "x/y"}, licence={"label": "CC0"}, raw_root=raw,
                       processed_root=proc, parameters={"W": 32}, statistics={})  # fmt: skip
    assert list(m["raw_files"]) == ["sub/a.csv"]
    assert manifest.dumps(m) == manifest.dumps(dict(reversed(list(m.items()))))
    assert manifest.reproducible(m, raw, proc) == []
    (proc / "od.npz").write_bytes(b"\x00\x02")
    assert manifest.reproducible(m, raw, proc) == ["processed:od.npz"]
