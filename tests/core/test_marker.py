import cv2
import numpy as np
import pytest

from app.core.errors import UnsupportedImageError
from app.core.marker import HsvRange, find_marker, segment_marker

WIDTH, HEIGHT = 160, 120
BLUE = (255, 0, 0)  # BGR; pure blue is H = 120, S = 255, V = 255
RED = (0, 0, 255)  # H = 0
BLUE_RANGE = HsvRange()  # the defaults describe a blue marker
# Wraps around 0: hue 170-179 and 0-10.
RED_RANGE = HsvRange(h_min=170, h_max=10)


def frame_with_circle(
    center: tuple[int, int], radius: int, color: tuple[int, int, int]
) -> np.ndarray:
    image = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    cv2.circle(image, center, radius, color, thickness=cv2.FILLED)
    return image


def test_mask_is_white_on_the_marker_and_black_elsewhere() -> None:
    image = frame_with_circle((40, 30), 10, BLUE)

    mask = segment_marker(image, BLUE_RANGE)

    assert mask.shape == (HEIGHT, WIDTH)
    assert mask.dtype == np.uint8
    assert mask[30, 40] == 255
    assert mask[100, 140] == 0


def test_other_colors_are_not_in_the_mask() -> None:
    image = frame_with_circle((40, 30), 10, RED)

    assert segment_marker(image, BLUE_RANGE).max() == 0


def test_dark_and_gray_pixels_are_rejected_by_the_s_and_v_limits() -> None:
    dark_blue = frame_with_circle((40, 30), 10, (30, 0, 0))  # V = 30
    pale_blue = frame_with_circle((40, 30), 10, (255, 220, 220))  # S = 35

    assert segment_marker(dark_blue, BLUE_RANGE).max() == 0
    assert segment_marker(pale_blue, BLUE_RANGE).max() == 0


def test_hue_range_can_wrap_around_zero_for_red() -> None:
    image = frame_with_circle((40, 30), 10, RED)

    assert segment_marker(image, RED_RANGE)[30, 40] == 255
    assert segment_marker(frame_with_circle((40, 30), 10, BLUE), RED_RANGE).max() == 0


def test_single_noise_pixels_are_removed_from_the_mask() -> None:
    image = frame_with_circle((40, 30), 10, BLUE)
    image[100, 140] = BLUE

    mask = segment_marker(image, BLUE_RANGE)

    assert mask[100, 140] == 0
    assert mask[30, 40] == 255


def test_segmentation_needs_a_color_image() -> None:
    with pytest.raises(UnsupportedImageError):
        segment_marker(np.zeros((HEIGHT, WIDTH), dtype=np.uint8), BLUE_RANGE)


def test_marker_center_and_area_are_found() -> None:
    mask = segment_marker(frame_with_circle((40, 30), 10, BLUE), BLUE_RANGE)

    marker = find_marker(mask, min_area=50)

    assert marker is not None
    assert marker.x == pytest.approx(40, abs=0.5)
    assert marker.y == pytest.approx(30, abs=0.5)
    # A drawn circle of radius 10 covers about pi * 10^2 = 314 px.
    assert marker.area == pytest.approx(314, rel=0.1)


def test_largest_blob_wins_when_there_are_several() -> None:
    image = frame_with_circle((40, 30), 6, BLUE)
    cv2.circle(image, (120, 90), 15, BLUE, thickness=cv2.FILLED)

    marker = find_marker(segment_marker(image, BLUE_RANGE), min_area=50)

    assert marker is not None
    assert marker.x == pytest.approx(120, abs=0.5)
    assert marker.y == pytest.approx(90, abs=0.5)


def test_no_marker_in_an_empty_mask() -> None:
    assert find_marker(np.zeros((HEIGHT, WIDTH), dtype=np.uint8), min_area=50) is None


def test_blob_smaller_than_min_area_is_not_a_marker() -> None:
    mask = segment_marker(frame_with_circle((40, 30), 5, BLUE), BLUE_RANGE)

    assert find_marker(mask, min_area=500) is None
