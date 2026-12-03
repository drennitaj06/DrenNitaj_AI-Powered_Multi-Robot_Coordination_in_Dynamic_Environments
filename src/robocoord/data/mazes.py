"""K3 maze adapter (``06`` §4.5): Kaggle ``mexwell/maze-dataset`` text files → occupancy grids.

Observed format (first downloaded file, ``imperfect_maze/maze0_dim52.txt``, 2026-11-30): one
maze per file, rows of space-separated ``0``/``1`` values, ``1`` = wall, ``0`` = open; a file
named ``…_dim<d>.txt`` holds a ``(2d + 1) × (2d + 1)`` array (the generator on the dataset page
builds ``np.ones((2d + 1, 2d + 1))`` and carves passages). The first text row is the top row of
the grid (``OccupancyGrid.from_rows`` convention). Openings on the border are open cells.

Conversion is lossless apart from one documented step: if the open space is not connected,
only the largest 4-connected component is kept (the rest is walled) and its share is reported.
"""

from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import numpy.typing as npt

from robocoord.core.grid import OccupancyGrid

_NAME = re.compile(r"maze(?P<index>\d+)_dim(?P<dim>\d+)\.txt$")

BoolArray = npt.NDArray[np.bool_]


class MazeFormatError(ValueError):
    """A maze file does not have the observed format."""


@dataclass(frozen=True)
class MazeInfo:
    """Facts about one converted maze (stored in the manifest statistics)."""

    file: str
    kind: str  # "perfect", "imperfect" or "unknown" (from the parent folder name)
    index: int | None
    dim: int | None
    rows: int
    cols: int
    open_cells: int
    kept_cells: int

    @property
    def kept_share(self) -> float:
        return self.kept_cells / self.open_cells if self.open_cells else 0.0


def parse_walls(text: str) -> BoolArray:
    """``True`` = wall. Raises :class:`MazeFormatError` on ragged rows or values ∉ {0, 1}."""
    rows = [line.split() for line in text.splitlines() if line.strip()]
    if not rows:
        raise MazeFormatError("empty maze file")
    width = len(rows[0])
    if any(len(r) != width for r in rows):
        raise MazeFormatError("ragged rows")
    bad = {v for r in rows for v in r} - {"0", "1"}
    if bad:
        raise MazeFormatError(f"unexpected values {sorted(bad)[:5]}")
    return np.array([[v == "1" for v in r] for r in rows], dtype=bool)


def largest_component(walls: BoolArray) -> BoolArray:
    """Walls with every open cell outside the largest 4-connected open component walled in.
    Ties between equal-size components go to the one met first in row-major order."""
    h, w = walls.shape
    label = np.full((h, w), -1, dtype=np.int64)
    sizes: list[int] = []
    for r0 in range(h):
        for c0 in range(w):
            if walls[r0, c0] or label[r0, c0] >= 0:
                continue
            k = len(sizes)
            label[r0, c0] = k
            queue = deque([(r0, c0)])
            n = 0
            while queue:
                r, c = queue.popleft()
                n += 1
                for rr, cc in ((r, c + 1), (r - 1, c), (r, c - 1), (r + 1, c)):
                    if 0 <= rr < h and 0 <= cc < w and not walls[rr, cc] and label[rr, cc] < 0:
                        label[rr, cc] = k
                        queue.append((rr, cc))
            sizes.append(n)
    if not sizes:
        raise MazeFormatError("the maze has no open cell")
    best = int(np.argmax(sizes))  # argmax returns the first maximum
    out: BoolArray = np.logical_or(walls, label != best)
    return out


def to_grid(walls: BoolArray) -> OccupancyGrid:
    """First array row = top row of the grid."""
    return OccupancyGrid.from_rows(["".join("@" if b else "." for b in row) for row in walls])


def convert(path: Path) -> tuple[OccupancyGrid, MazeInfo]:
    """Read, validate and convert one maze file."""
    walls = parse_walls(path.read_text(encoding="utf-8"))
    m = _NAME.search(path.name)
    index = int(m["index"]) if m else None
    dim = int(m["dim"]) if m else None
    if dim is not None and walls.shape != (2 * dim + 1, 2 * dim + 1):
        raise MazeFormatError(f"{path.name}: shape {walls.shape} != (2d+1, 2d+1) for d = {dim}")
    kept = largest_component(walls)
    parent = path.parent.name.lower()
    kind = "imperfect" if "imperfect" in parent else "perfect" if "perfect" in parent else "unknown"
    info = MazeInfo(
        file=path.as_posix(),
        kind=kind,
        index=index,
        dim=dim,
        rows=int(walls.shape[0]),
        cols=int(walls.shape[1]),
        open_cells=int((~walls).sum()),
        kept_cells=int((~kept).sum()),
    )
    return to_grid(kept), info
