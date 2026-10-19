import numpy as np
import pytest

from app.core.errors import InvalidParameterError, InvalidRoiError, OutputTooLargeError
from app.core.geometry import (
    CanvasMode,
    FlipMode,
    Interpolation,
    QuarterTurn,
    ScaleMode,
    border_value,
    check_output_size,
    crop,
    flip,
    rotate,
    rotate_quarter,
    rotated_size,
    scale,
    scaled_size,
    translate,
)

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


RED_BGR = (0, 0, 255)


@pytest.mark.parametrize(
    ("angle", "canvas", "expected"),
    [
        (30, CanvasMode.SAME, (640, 420)),
        # 640*cos30 + 420*sin30 = 764.3 -> 765; 640*sin30 + 420*cos30 = 683.7 -> 684
        (30, CanvasMode.EXPANDED, (765, 684)),
        (-30, CanvasMode.EXPANDED, (765, 684)),
        # Exactly 90 degrees must give 420 x 640, not 421 x 641 from rounding noise.
        (90, CanvasMode.EXPANDED, (420, 640)),
        (0, CanvasMode.EXPANDED, (640, 420)),
    ],
)
def test_rotated_size(angle: float, canvas: CanvasMode, expected: tuple[int, int]) -> None:
    assert rotated_size(640, 420, angle, canvas) == expected


def test_rotate_by_zero_returns_copy() -> None:
    image = make_marked_image()

    result = rotate(image, 0, CanvasMode.SAME, RED_BGR)

    np.testing.assert_array_equal(result, image)
    assert result is not image


def test_rotate_90_on_expanded_canvas_matches_quarter_turn() -> None:
    # Positive angle = clockwise, the same direction as the quarter turns.
    image = make_marked_image()

    result = rotate(image, 90, CanvasMode.EXPANDED, RED_BGR)

    np.testing.assert_array_equal(result, rotate_quarter(image, QuarterTurn.CW_90))


def test_rotate_on_same_canvas_fills_corners_with_background() -> None:
    image = np.full((20, 20, 3), 255, dtype=np.uint8)

    result = rotate(image, 45, CanvasMode.SAME, RED_BGR)

    assert result.shape == image.shape
    assert tuple(result[0, 0]) == RED_BGR  # corner uncovered by the turned square
    assert tuple(result[10, 10]) == (255, 255, 255)  # center stays inside the image


def test_rotate_on_expanded_canvas_keeps_whole_image() -> None:
    image = np.full((20, 20, 3), 255, dtype=np.uint8)

    result = rotate(image, 45, CanvasMode.EXPANDED, RED_BGR)

    # 20 * (cos45 + sin45) = 28.3 -> 29; the four tips of the square touch the edges.
    assert result.shape == (29, 29, 3)
    assert tuple(result[0, 0]) == RED_BGR
    assert result[0, 14].min() > 0  # top tip of the turned square is on the canvas


@pytest.mark.parametrize(
    ("channels", "expected"),
    [
        (3, (0, 0, 255)),
        (4, (0, 0, 255, 255)),  # alpha 255: the background is opaque
        (1, (76,)),  # red as gray: round(0.299 * 255) = 76 (BT.601, as in grayscale)
    ],
)
def test_border_value_matches_number_of_channels(channels: int, expected: tuple) -> None:
    assert border_value(RED_BGR, channels) == expected


def test_rotate_grayscale_image_uses_gray_background() -> None:
    image = np.full((20, 20), 255, dtype=np.uint8)

    result = rotate(image, 45, CanvasMode.SAME, RED_BGR)

    assert result.ndim == 2
    assert result[0, 0] == 76


@pytest.mark.parametrize(
    ("factor", "expected"),
    [(0.5, (320, 210)), (3, (1920, 1260)), (1 / 3, (213, 140))],
)
def test_scaled_size_by_factor(factor: float, expected: tuple[int, int]) -> None:
    assert scaled_size(640, 420, ScaleMode.FACTOR, factor, None, None) == expected


def test_scaled_size_by_target_size_ignores_factor() -> None:
    assert scaled_size(640, 420, ScaleMode.SIZE, 1.0, 100, 50) == (100, 50)


@pytest.mark.parametrize("factor", [0, -1.5])
def test_non_positive_factor_is_rejected(factor: float) -> None:
    with pytest.raises(InvalidParameterError, match="factor"):
        scaled_size(640, 420, ScaleMode.FACTOR, factor, None, None)


def test_factor_giving_zero_pixels_is_rejected() -> None:
    with pytest.raises(InvalidParameterError, match="0 px"):
        scaled_size(640, 420, ScaleMode.FACTOR, 0.001, None, None)


@pytest.mark.parametrize(("width", "height"), [(0, 50), (100, -1), (None, 50), (100, None)])
def test_invalid_target_size_is_rejected(width: int | None, height: int | None) -> None:
    with pytest.raises(InvalidParameterError):
        scaled_size(640, 420, ScaleMode.SIZE, 1.0, width, height)


@pytest.mark.parametrize("interpolation", list(Interpolation))
def test_scale_gives_exact_target_size(interpolation: Interpolation) -> None:
    result = scale(make_marked_image(), 3, 2, interpolation)

    assert result.shape == (2, 3, 3)


def test_scale_rejects_zero_size() -> None:
    with pytest.raises(InvalidParameterError):
        scale(make_marked_image(), 0, 2, Interpolation.LINEAR)


def test_nearest_keeps_only_original_values() -> None:
    # Nearest neighbour copies pixels, so no new gray levels appear;
    # linear interpolation mixes the black and white pixels.
    image = np.zeros((4, 4), dtype=np.uint8)
    image[:, ::2] = 255

    nearest = scale(image, 7, 7, Interpolation.NEAREST)
    linear = scale(image, 7, 7, Interpolation.LINEAR)

    assert set(np.unique(nearest)) <= {0, 255}
    assert len(np.unique(linear)) > 2


@pytest.mark.parametrize(("width", "height"), [(8192, 3000), (1, 1)])
def test_size_within_limits_is_accepted(width: int, height: int) -> None:
    check_output_size(width, height, max_side=8192, max_pixels=25_000_000)


@pytest.mark.parametrize(("width", "height"), [(8193, 10), (10, 8193), (5000, 5001)])
def test_size_over_limits_is_rejected(width: int, height: int) -> None:
    with pytest.raises(OutputTooLargeError, match="limit"):
        check_output_size(width, height, max_side=8192, max_pixels=25_000_000)


def test_translate_moves_marker_right_and_down() -> None:
    result = translate(make_marked_image(), 2, 1, RED_BGR)

    assert result.shape == (HEIGHT, WIDTH, 3)
    assert tuple(result[1, 2]) == (MARKER, MARKER, MARKER)
    # Uncovered places: the first 2 columns and the first row.
    assert all(tuple(pixel) == RED_BGR for pixel in result[:, :2].reshape(-1, 3))
    assert all(tuple(pixel) == RED_BGR for pixel in result[0])


def test_translate_with_negative_shift_uncovers_right_and_bottom() -> None:
    image = np.full((HEIGHT, WIDTH, 3), 255, dtype=np.uint8)

    result = translate(image, -1, -1, RED_BGR)

    assert tuple(result[HEIGHT - 1, 0]) == RED_BGR
    assert tuple(result[0, WIDTH - 1]) == RED_BGR
    assert tuple(result[0, 0]) == (255, 255, 255)


def test_translate_by_zero_returns_copy() -> None:
    image = make_marked_image()

    result = translate(image, 0, 0, RED_BGR)

    np.testing.assert_array_equal(result, image)
    assert result is not image


def test_crop_returns_exact_region() -> None:
    image = np.arange(HEIGHT * WIDTH, dtype=np.uint8).reshape(HEIGHT, WIDTH)

    result = crop(image, x=1, y=2, width=3, height=2)

    np.testing.assert_array_equal(result, image[2:4, 1:4])


def test_crop_returns_independent_copy() -> None:
    image = make_marked_image()

    result = crop(image, 0, 0, 2, 2)
    result[0, 0] = 7

    assert image[0, 0, 0] == MARKER


def test_crop_of_whole_image_is_allowed() -> None:
    assert crop(make_marked_image(), 0, 0, WIDTH, HEIGHT).shape == (HEIGHT, WIDTH, 3)


@pytest.mark.parametrize(("width", "height"), [(0, 2), (2, 0), (-1, 2)])
def test_empty_roi_is_rejected(width: int, height: int) -> None:
    with pytest.raises(InvalidRoiError, match="empty"):
        crop(make_marked_image(), 0, 0, width, height)


@pytest.mark.parametrize(
    ("x", "y", "width", "height"),
    [
        (-1, 0, 2, 2),  # starts left of the image
        (0, -1, 2, 2),  # starts above the image
        (5, 0, 2, 2),  # 5 + 2 > 6: ends past the right edge
        (0, 3, 2, 2),  # 3 + 2 > 4: ends past the bottom edge
    ],
)
def test_roi_outside_image_is_rejected(x: int, y: int, width: int, height: int) -> None:
    with pytest.raises(InvalidRoiError, match="outside"):
        crop(make_marked_image(), x, y, width, height)
