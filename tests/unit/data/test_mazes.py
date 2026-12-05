"""K3 maze adapter on synthetic fixtures (``tests/fixtures/data/mazes``)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from robocoord.core.mapio import format_movingai, parse_movingai
from robocoord.data import mazes

FIX = Path(__file__).resolve().parents[2] / "fixtures" / "data" / "mazes"


def test_perfect_fixture_converts_losslessly_and_round_trips() -> None:
    grid, info = mazes.convert(FIX / "perfect_maze" / "maze0_dim2.txt")
    assert (info.kind, info.index, info.dim, info.rows, info.cols) == ("perfect", 0, 2, 5, 5)
    assert info.open_cells == info.kept_cells == 9 and info.kept_share == 1.0
    assert grid.to_rows() == [
        "@@@@@",
        "....@",
        "@@@.@",
        "@....",
        "@@@@@",
    ]
    assert grid.is_free((0, 3)) and not grid.is_free((0, 4))  # first text row is the top (y = 4)
    assert parse_movingai(format_movingai(grid)).to_rows() == grid.to_rows()


def test_imperfect_fixture_keeps_only_largest_component() -> None:
    grid, info = mazes.convert(FIX / "imperfect_maze" / "maze7_dim2.txt")
    assert info.kind == "imperfect" and info.open_cells == 6 and info.kept_cells == 3
    assert info.kept_share == pytest.approx(0.5)
    assert grid.num_free() == 3


def test_format_errors(tmp_path: Path) -> None:
    with pytest.raises(mazes.MazeFormatError):
        mazes.parse_walls("1 0\n1\n")
    with pytest.raises(mazes.MazeFormatError):
        mazes.parse_walls("1 2\n1 1\n")
    with pytest.raises(mazes.MazeFormatError):
        mazes.largest_component(np.ones((3, 3), dtype=bool))
    bad = tmp_path / "maze1_dim3.txt"  # dim 3 needs 7 x 7
    bad.write_text("1 1 1\n1 0 1\n1 1 1\n", "utf-8")
    with pytest.raises(mazes.MazeFormatError):
        mazes.convert(bad)


def test_largest_component_tie_breaks_row_major() -> None:
    walls = mazes.parse_walls("0 1 0\n")
    kept = mazes.largest_component(walls)
    assert kept.tolist() == [[False, True, True]]
