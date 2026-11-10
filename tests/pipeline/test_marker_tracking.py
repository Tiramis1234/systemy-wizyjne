import cv2
import numpy as np
import pytest

from app.core.marker import GridCell
from app.pipeline.marker_tracking import (
    MarkerParams,
    game_direction,
    pick_marker_color,
    track_frame,
)

WIDTH, HEIGHT = 160, 120  # one cell of the 8 x 8 grid is 20 x 15 px
BLUE = (255, 0, 0)
GREEN = (0, 255, 0)
# Small synthetic frames: the default min_area is meant for a real camera frame.
# An 8 x 8 grid here, so the tests also cover a grid finer than the default.
PARAMS = MarkerParams(min_area=50, mirror=False, grid_size=8)


def frame_with_circle(center: tuple[int, int], color: tuple[int, int, int] = BLUE) -> np.ndarray:
    image = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    cv2.circle(image, center, 8, color, thickness=cv2.FILLED)
    return image


def test_marker_position_is_the_center_of_its_cell() -> None:
    result = track_frame(frame_with_circle((30, 100)), PARAMS)

    assert result.cell == GridCell(col=1, row=6)
    assert result.position == (0.1875, 0.8125)


def test_no_marker_gives_no_position() -> None:
    result = track_frame(np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8), PARAMS)

    assert result.marker is None
    assert result.cell is None
    assert result.position is None
    assert result.direction is None
    assert "not visible" in result.explanation


def test_mirror_flips_left_and_right_but_not_up_and_down() -> None:
    mirrored = PARAMS.model_copy(update={"mirror": True})

    result = track_frame(frame_with_circle((30, 100)), mirrored)

    assert result.cell == GridCell(col=6, row=6)
    # The preview is mirrored too, so the marker is drawn where it is reported.
    assert result.mask[100, WIDTH - 1 - 30] == 255
    assert result.mask[100, 30] == 0


def test_result_has_previews_of_the_frame_size() -> None:
    result = track_frame(frame_with_circle((30, 100)), PARAMS)

    assert result.overlay.shape == (HEIGHT, WIDTH, 3)
    assert result.mask.shape == (HEIGHT, WIDTH)


@pytest.mark.parametrize(
    ("position", "expected"),
    [
        ((0.0625, 0.4375), (-1, 0)),
        ((0.1875, 0.4375), (-1, 0)),
        ((0.3125, 0.4375), (0, 0)),
        ((0.6875, 0.5625), (0, 0)),
        ((0.8125, 0.5625), (1, 0)),
        ((0.4375, 0.0625), (0, -1)),
        ((0.4375, 0.9375), (0, 1)),
        ((0.9375, 0.0625), (1, -1)),
    ],
)
def test_game_direction_follows_the_quarter_thresholds(
    position: tuple[float, float], expected: tuple[int, int]
) -> None:
    assert game_direction(position) == expected


def test_explanation_names_the_cell_the_position_and_the_game_command() -> None:
    result = track_frame(frame_with_circle((30, 100)), PARAMS)

    assert result.direction == (-1, 1)
    assert "column 1, row 6" in result.explanation
    assert "u = 0.1875" in result.explanation
    assert "left + down" in result.explanation


def test_explanation_says_stop_in_the_middle() -> None:
    result = track_frame(frame_with_circle((80, 60)), PARAMS)

    assert result.direction == (0, 0)
    assert "STOP" in result.explanation


def test_picking_a_color_changes_only_the_hsv_range() -> None:
    frame = frame_with_circle((30, 100), GREEN)

    picked = pick_marker_color(frame, x=30, y=100, params=PARAMS)

    assert picked.hsv_range != PARAMS.hsv_range
    assert picked.min_area == PARAMS.min_area
    assert track_frame(frame, picked).cell == GridCell(col=1, row=6)
    assert track_frame(frame, PARAMS).cell is None


def test_picking_uses_the_mirrored_preview_coordinates() -> None:
    mirrored = PARAMS.model_copy(update={"mirror": True})
    frame = frame_with_circle((30, 100), GREEN)

    # On the mirrored preview the circle is seen at x = 159 - 30.
    picked = pick_marker_color(frame, x=WIDTH - 1 - 30, y=100, params=mirrored)

    assert track_frame(frame, picked).cell == GridCell(col=6, row=6)


def test_default_grid_is_three_by_three() -> None:
    assert MarkerParams().grid_size == 3


@pytest.mark.parametrize(
    ("center", "cell", "direction"),
    [
        ((20, 20), GridCell(col=0, row=0), (-1, -1)),
        ((80, 20), GridCell(col=1, row=0), (0, -1)),
        ((140, 60), GridCell(col=2, row=1), (1, 0)),
        ((80, 60), GridCell(col=1, row=1), (0, 0)),
        ((20, 100), GridCell(col=0, row=2), (-1, 1)),
    ],
)
def test_each_cell_of_the_default_grid_is_one_game_command(
    center: tuple[int, int], cell: GridCell, direction: tuple[int, int]
) -> None:
    params = MarkerParams(min_area=50, mirror=False)

    result = track_frame(frame_with_circle(center), params)

    assert result.cell == cell
    assert result.direction == direction
