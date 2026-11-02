import cv2
import numpy as np
import pytest

from app.core.equalization import equalize_clahe, equalize_global
from app.core.errors import InvalidParameterError, UnsupportedImageError

# OpenCV defaults for the CLAHE grid; clip limit from the OpenCV tutorial.
CLIP = 2.0
GRID = 8


def low_contrast_gray() -> np.ndarray:
    """64 x 64 ramp using only the values 100-120."""
    ramp = np.linspace(100, 120, 64).astype(np.uint8)
    return np.tile(ramp, (64, 1))


def low_contrast_color() -> np.ndarray:
    """The same ramp as brightness of one orange-like color."""
    gray = low_contrast_gray()
    return cv2.merge([(gray * 0.5).astype(np.uint8), (gray * 0.8).astype(np.uint8), gray])


def lab_channels(image: np.ndarray) -> list[np.ndarray]:
    return list(cv2.split(cv2.cvtColor(image, cv2.COLOR_BGR2LAB)))


def spread(image: np.ndarray) -> int:
    return int(image.max()) - int(image.min())


def test_global_stretches_a_low_contrast_gray_image() -> None:
    result = equalize_global(low_contrast_gray())

    assert result.ndim == 2
    assert spread(result) > 200


def test_global_equals_opencv_on_a_gray_image() -> None:
    image = low_contrast_gray()

    assert np.array_equal(equalize_global(image), cv2.equalizeHist(image))


def test_global_on_color_changes_lightness_and_keeps_chroma() -> None:
    image = low_contrast_color()

    result = equalize_global(image)

    light_before, a_before, b_before = lab_channels(image)
    light_after, a_after, b_after = lab_channels(result)
    assert spread(light_after) > spread(light_before)
    # Not exactly equal: the conversions round, and BGR limits which colors exist.
    assert np.abs(a_after.astype(int) - a_before.astype(int)).mean() < 5
    assert np.abs(b_after.astype(int) - b_before.astype(int)).mean() < 5


def test_clahe_raises_local_contrast_of_a_gray_image() -> None:
    image = low_contrast_gray()

    result = equalize_clahe(image, CLIP, GRID, GRID)

    assert result.ndim == 2
    assert spread(result) > spread(image)


def test_higher_clip_limit_gives_more_contrast() -> None:
    image = low_contrast_gray()

    weak = equalize_clahe(image, 1.0, GRID, GRID)
    strong = equalize_clahe(image, 8.0, GRID, GRID)

    assert strong.std() > weak.std()


def test_clahe_on_color_changes_lightness_and_keeps_chroma() -> None:
    image = low_contrast_color()

    result = equalize_clahe(image, CLIP, GRID, GRID)

    light_before, a_before, b_before = lab_channels(image)
    light_after, a_after, b_after = lab_channels(result)
    assert spread(light_after) > spread(light_before)
    assert np.abs(a_after.astype(int) - a_before.astype(int)).mean() < 5
    assert np.abs(b_after.astype(int) - b_before.astype(int)).mean() < 5


def test_clahe_grid_can_differ_between_axes() -> None:
    result = equalize_clahe(low_contrast_gray(), CLIP, 4, 2)

    assert result.shape == (64, 64)


@pytest.mark.parametrize("method", [equalize_global, lambda i: equalize_clahe(i, CLIP, GRID, GRID)])
def test_alpha_is_kept_and_input_is_not_changed(method) -> None:
    color = low_contrast_color()
    alpha = np.full(color.shape[:2], 7, dtype=np.uint8)
    image = np.dstack((color, alpha))
    original = image.copy()

    result = method(image)

    assert result.shape == image.shape
    assert np.array_equal(result[:, :, 3], alpha)
    assert np.array_equal(image, original)


@pytest.mark.parametrize(("width", "height"), [(0, 8), (8, 0), (-1, 8)])
def test_invalid_grid_is_rejected(width: int, height: int) -> None:
    with pytest.raises(InvalidParameterError, match="grid"):
        equalize_clahe(low_contrast_gray(), CLIP, width, height)


def test_grid_larger_than_the_image_is_rejected() -> None:
    small = np.zeros((4, 16), dtype=np.uint8)

    with pytest.raises(InvalidParameterError, match="larger than the image"):
        equalize_clahe(small, CLIP, 8, 8)


@pytest.mark.parametrize("clip_limit", [0, -1])
def test_non_positive_clip_limit_is_rejected(clip_limit: float) -> None:
    with pytest.raises(InvalidParameterError, match="[Cc]lip"):
        equalize_clahe(low_contrast_gray(), clip_limit, GRID, GRID)


@pytest.mark.parametrize("method", [equalize_global, lambda i: equalize_clahe(i, CLIP, GRID, GRID)])
def test_only_8_bit_images_are_accepted(method) -> None:
    with pytest.raises(UnsupportedImageError, match="8-bit"):
        method(np.zeros((16, 16), dtype=np.uint16))
