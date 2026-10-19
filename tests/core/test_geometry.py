import numpy as np
import pytest

from app.core.geometry import FlipMode, QuarterTurn, flip, rotate_quarter

# Synthetic test image: 4 rows x 6 columns, black, with one white marker pixel
# in the top-left corner. Every transformation moves the marker to a corner we
# can predict, and the non-square shape shows whether width and height swapped.
HEIGHT = 4
WIDTH = 6
MARKER = 255


def make_marked_image() -> np.ndarray:
    image = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    image[0, 0] = MARKER
    return image


def marker_position(image: np.ndarray) -> tuple[int, int]:
    """(row, column) of the marker pixel."""
    rows, columns = np.nonzero(image[:, :, 0] == MARKER)
    return int(rows[0]), int(columns[0])


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        (FlipMode.NONE, (0, 0)),
        (FlipMode.HORIZONTAL, (0, WIDTH - 1)),  # mirror left <-> right
        (FlipMode.VERTICAL, (HEIGHT - 1, 0)),  # mirror top <-> bottom
        (FlipMode.BOTH, (HEIGHT - 1, WIDTH - 1)),
    ],
)
def test_flip_moves_marker_to_expected_corner(mode: FlipMode, expected: tuple[int, int]) -> None:
    result = flip(make_marked_image(), mode)

    assert result.shape == (HEIGHT, WIDTH, 3)
    assert marker_position(result) == expected


@pytest.mark.parametrize(
    ("turn", "expected_shape", "expected"),
    [
        (QuarterTurn.NONE, (HEIGHT, WIDTH), (0, 0)),
        # Clockwise: the top-left corner goes to the top-right, width and height swap.
        (QuarterTurn.CW_90, (WIDTH, HEIGHT), (0, HEIGHT - 1)),
        (QuarterTurn.CW_180, (HEIGHT, WIDTH), (HEIGHT - 1, WIDTH - 1)),
        (QuarterTurn.CW_270, (WIDTH, HEIGHT), (WIDTH - 1, 0)),
    ],
)
def test_rotate_quarter_moves_marker_and_swaps_sides(
    turn: QuarterTurn, expected_shape: tuple[int, int], expected: tuple[int, int]
) -> None:
    result = rotate_quarter(make_marked_image(), turn)

    assert result.shape[:2] == expected_shape
    assert marker_position(result) == expected


def test_flip_does_not_modify_input() -> None:
    image = make_marked_image()

    flip(image, FlipMode.BOTH)

    np.testing.assert_array_equal(image, make_marked_image())
