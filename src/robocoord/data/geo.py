"""Coordinates → grid cells (``06`` §4.2; definitions in the Issue 7/8 protocol §7.1).

Local equirectangular projection, a percentile clip box, an independent-axis affine map onto
``[0, W) × [0, H)`` and BFS snapping of blocked cells to the nearest free cell. NumPy only.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from robocoord.core.grid import OccupancyGrid
from robocoord.core.types import Cell

#: Mean Earth radius (IUGG), metres.
EARTH_RADIUS_M = 6_371_008.8

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]


def project(
    lon: FloatArray, lat: FloatArray, lon0: float, lat0: float
) -> tuple[FloatArray, FloatArray]:
    """Equirectangular projection around ``(lon0, lat0)`` (degrees in, metres out)."""
    lam, phi = np.radians(np.asarray(lon, float)), np.radians(np.asarray(lat, float))
    x = EARTH_RADIUS_M * (lam - np.radians(lon0)) * np.cos(np.radians(lat0))
    y = EARTH_RADIUS_M * (phi - np.radians(lat0))
    return x, y


@dataclass(frozen=True)
class Box:
    """Axis-aligned box ``[x_lo, x_hi] × [y_lo, y_hi]`` (projected metres or degrees)."""

    x_lo: float
    x_hi: float
    y_lo: float
    y_hi: float

    def __post_init__(self) -> None:
        if not (self.x_hi > self.x_lo and self.y_hi > self.y_lo):
            raise ValueError(f"degenerate box {self}")

    def contains(self, x: FloatArray, y: FloatArray) -> npt.NDArray[np.bool_]:
        return (x >= self.x_lo) & (x <= self.x_hi) & (y >= self.y_lo) & (y <= self.y_hi)

    @property
    def aspect(self) -> float:
        """Width / height (reported: the affine map scales the axes independently)."""
        return (self.x_hi - self.x_lo) / (self.y_hi - self.y_lo)


def clip_box(x: FloatArray, y: FloatArray, lo_pct: float = 1.0, hi_pct: float = 99.0) -> Box:
    """Per-axis ``[lo_pct, hi_pct]`` percentile box of the given points (pickups ∪ drop-offs)."""
    xl, xh = np.percentile(x, [lo_pct, hi_pct])
    yl, yh = np.percentile(y, [lo_pct, hi_pct])
    return Box(float(xl), float(xh), float(yl), float(yh))


def to_cells(
    x: FloatArray, y: FloatArray, box: Box, width: int, height: int
) -> tuple[IntArray, IntArray]:
    """Affine map of points inside ``box`` onto cell indices (``⌊W·u⌋`` clamped to ``W − 1``)."""
    if not np.all(box.contains(x, y)):
        raise ValueError("points outside the clip box must be dropped before mapping")
    cx = np.floor(width * (x - box.x_lo) / (box.x_hi - box.x_lo)).astype(np.int64)
    cy = np.floor(height * (y - box.y_lo) / (box.y_hi - box.y_lo)).astype(np.int64)
    return np.minimum(cx, width - 1), np.minimum(cy, height - 1)


def snap(
    grid: OccupancyGrid, cell: Cell, rng: np.random.Generator | None = None
) -> tuple[Cell, int]:
    """Nearest free cell by 4-connected BFS over all in-bounds cells and its distance in steps;
    ``(cell, 0)`` if ``cell`` is already free.

    Ties between free cells at the same minimal distance: with ``rng`` one of them is drawn
    uniformly (no preferred direction); without it, the first found in E, N, W, S expansion order
    (deterministic, but it shifts snapped mass towards the east and north — see the protocol
    review of §7.4b)."""
    if grid.is_free(cell):
        return cell, 0
    seen = {cell}
    frontier = [cell]
    d = 0
    while frontier:
        d += 1
        nxt: list[Cell] = []
        hits: list[Cell] = []
        for x, y in frontier:
            for n in ((x + 1, y), (x, y + 1), (x - 1, y), (x, y - 1)):
                if n in seen or not grid.in_bounds(n):
                    continue
                seen.add(n)
                (hits if grid.is_free(n) else nxt).append(n)
        if hits:
            if rng is None:
                return hits[0], d
            return hits[int(rng.integers(len(hits)))], d
        frontier = nxt
    raise ValueError("the grid has no free cell")
