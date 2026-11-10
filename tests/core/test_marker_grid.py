import numpy as np
import pytest

from app.core.errors import InvalidParameterError
from app.core.marker import GridCell, MarkerDetection, cell_center, draw_overlay, to_grid_cell

WIDTH, HEIGHT = 160, 120  # one cell of an 8 x 8 grid is 20 x 15 px
GRID = 8


@pytest.mark.parametrize(
    ("x", "y", "expected"),
    [
        (0, 0, GridCell(col=0, row=0)),
        (19.9, 14.9, GridCell(col=0, row=0)),
        (20, 15, GridCell(col=1, row=1)),
        (80, 60, GridCell(col=4, row=4)),
        (159, 119, GridCell(col=7, row=7)),
    ],
)
def test_point_is_assigned_to_its_cell(x: float, y: float, expected: GridCell) -> None:
    assert to_grid_cell(x, y, WIDTH, HEIGHT, GRID) == expected


def test_point_on_the_far_border_belongs_to_the_last_cell() -> None:
    # x = width would give column 8, which does not exist in a grid of 8.
    assert to_grid_cell(WIDTH, HEIGHT, WIDTH, HEIGHT, GRID) == GridCell(col=7, row=7)


def test_grid_size_must_be_positive() -> None:
    with pytest.raises(InvalidParameterError):
        to_grid_cell(10, 10, WIDTH, HEIGHT, 0)


def test_cell_center_is_a_fraction_of_the_frame() -> None:
    # Cell 0 covers 0 - 1/8, so its middle is 1/16; every next one is 1/8 further.
    assert cell_center(GridCell(col=0, row=0), GRID) == (0.0625, 0.0625)
    assert cell_center(GridCell(col=7, row=3), GRID) == (0.9375, 0.4375)


def test_every_cell_center_stays_inside_zero_to_one() -> None:
    for index in range(GRID):
        u, v = cell_center(GridCell(col=index, row=index), GRID)
        assert 0 < u < 1
        assert 0 < v < 1


def test_overlay_draws_grid_lines_and_keeps_the_input_unchanged() -> None:
    image = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)

    overlay = draw_overlay(image, marker=None, cell=None, grid_size=GRID)

    assert image.max() == 0
    assert overlay.shape == image.shape
    assert overlay[7, 20].any()  # vertical line between columns 0 and 1
    assert overlay[15, 10].any()  # horizontal line between rows 0 and 1
    assert not overlay[7, 10].any()  # inside a cell, away from the lines


def test_overlay_marks_the_cell_and_the_marker_center() -> None:
    image = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    marker = MarkerDetection(x=90, y=67, area=300)
    cell = to_grid_cell(marker.x, marker.y, WIDTH, HEIGHT, GRID)

    overlay = draw_overlay(image, marker=marker, cell=cell, grid_size=GRID)

    assert overlay[67, 90].any()  # marker center
    assert overlay[63, 84].any()  # inside the highlighted cell (4, 4)
    assert not overlay[100, 30].any()  # inside another cell
