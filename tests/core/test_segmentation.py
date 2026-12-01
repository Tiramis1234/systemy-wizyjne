import cv2
import numpy as np
import pytest

from app.core.errors import InvalidParameterError, InvalidRoiError, UnsupportedImageError
from app.core.segmentation import (
    AdaptiveMethod,
    MaskOperation,
    apply_mask,
    combine_masks,
    compare_masks,
    invert_mask,
    mask_percent,
    restrict_to_roi,
    threshold_adaptive,
    threshold_manual,
    threshold_otsu,
)

WIDTH, HEIGHT = 120, 80
DARK, LIGHT = 50, 200  # gray levels of the object and the background


def dark_square_on_light() -> np.ndarray:
    """Light background (200) with a dark 40 x 40 square (50) at x 20-59, y 20-59."""
    image = np.full((HEIGHT, WIDTH), LIGHT, dtype=np.uint8)
    cv2.rectangle(image, (20, 20), (59, 59), DARK, thickness=cv2.FILLED)
    return image


def test_manual_threshold_marks_pixels_above_the_threshold() -> None:
    mask = threshold_manual(dark_square_on_light(), threshold=128, invert=False)

    assert mask.dtype == np.uint8
    assert mask.shape == (HEIGHT, WIDTH)
    assert mask[5, 5] == 255  # background 200 > 128
    assert mask[40, 40] == 0  # square 50 <= 128


def test_inverted_manual_threshold_marks_the_dark_object() -> None:
    mask = threshold_manual(dark_square_on_light(), threshold=128, invert=True)

    assert mask[40, 40] == 255
    assert mask[5, 5] == 0
    assert np.count_nonzero(mask) == 40 * 40


def test_manual_threshold_is_strict_greater_than() -> None:
    # cv2.THRESH_BINARY: value > threshold -> 255, so a pixel equal to it is 0.
    image = np.full((4, 4), 100, dtype=np.uint8)

    assert threshold_manual(image, threshold=100, invert=False).max() == 0
    assert threshold_manual(image, threshold=99, invert=False).min() == 255


def test_manual_threshold_works_on_a_color_image_through_grayscale() -> None:
    color = cv2.cvtColor(dark_square_on_light(), cv2.COLOR_GRAY2BGR)

    mask = threshold_manual(color, threshold=128, invert=True)

    assert mask.shape == (HEIGHT, WIDTH)
    assert mask[40, 40] == 255


def test_otsu_returns_a_threshold_between_the_two_levels() -> None:
    mask, threshold = threshold_otsu(dark_square_on_light(), invert=True)

    assert DARK <= threshold < LIGHT
    assert np.count_nonzero(mask) == 40 * 40
    assert mask[40, 40] == 255


def test_adaptive_threshold_finds_an_object_under_a_light_gradient() -> None:
    # Background brightens from 60 (left) to 240 (right): one global threshold
    # cannot separate a dark object on the left from the dark background there.
    gradient = np.tile(np.linspace(60, 240, WIDTH), (HEIGHT, 1)).astype(np.uint8)
    image = gradient.copy()
    image[30:50, 10:30] = gradient[30:50, 10:30] - 40  # object 40 darker than its surroundings

    mask = threshold_adaptive(image, block_size=31, c=10, method=AdaptiveMethod.MEAN, invert=True)

    assert mask[40, 20] == 255  # the object
    assert mask[10, 20] == 0  # background next to it
    assert mask[10, 110] == 0  # bright background


def test_gaussian_adaptive_threshold_also_works() -> None:
    mask = threshold_adaptive(
        dark_square_on_light(), block_size=61, c=5, method=AdaptiveMethod.GAUSSIAN, invert=True
    )

    assert mask[40, 40] == 255
    assert mask[5, 100] == 0


@pytest.mark.parametrize("block_size", [1, 2, 10])
def test_adaptive_block_size_must_be_odd_and_at_least_3(block_size: int) -> None:
    with pytest.raises(InvalidParameterError, match="odd"):
        threshold_adaptive(
            dark_square_on_light(), block_size, c=5, method=AdaptiveMethod.MEAN, invert=False
        )


def test_threshold_rejects_a_non_8_bit_image() -> None:
    with pytest.raises(UnsupportedImageError):
        threshold_manual(np.zeros((4, 4), dtype=np.float32), threshold=128, invert=False)


# --- mask logic, ROI and the masked image -------------------------------------------


def left_half() -> np.ndarray:
    mask = np.zeros((HEIGHT, WIDTH), dtype=np.uint8)
    mask[:, : WIDTH // 2] = 255
    return mask


def top_half() -> np.ndarray:
    mask = np.zeros((HEIGHT, WIDTH), dtype=np.uint8)
    mask[: HEIGHT // 2, :] = 255
    return mask


def test_and_keeps_pixels_in_both_masks() -> None:
    mask = combine_masks(left_half(), top_half(), MaskOperation.AND)

    assert mask[10, 10] == 255  # top-left: in both
    assert mask[10, 100] == 0  # top-right: only in the top half
    assert np.count_nonzero(mask) == (WIDTH // 2) * (HEIGHT // 2)


def test_or_keeps_pixels_in_either_mask() -> None:
    mask = combine_masks(left_half(), top_half(), MaskOperation.OR)

    assert mask[10, 100] == 255
    assert mask[70, 10] == 255
    assert mask[70, 100] == 0  # bottom-right: in neither


def test_not_swaps_object_and_background() -> None:
    mask = invert_mask(left_half())

    assert mask[10, 10] == 0
    assert mask[10, 100] == 255


def test_combining_masks_of_different_sizes_is_rejected() -> None:
    with pytest.raises(InvalidParameterError, match="size"):
        combine_masks(left_half(), np.zeros((10, 10), dtype=np.uint8), MaskOperation.AND)


def test_restrict_to_roi_clears_everything_outside_and_keeps_the_size() -> None:
    full = np.full((HEIGHT, WIDTH), 255, dtype=np.uint8)

    mask = restrict_to_roi(full, x=10, y=20, width=30, height=40)

    assert mask.shape == (HEIGHT, WIDTH)
    assert np.count_nonzero(mask) == 30 * 40
    assert mask[20, 10] == 255  # top-left corner of the ROI
    assert mask[59, 39] == 255  # bottom-right corner of the ROI
    assert mask[19, 10] == 0
    assert mask[20, 40] == 0


def test_roi_outside_the_mask_is_rejected() -> None:
    with pytest.raises(InvalidRoiError):
        restrict_to_roi(left_half(), x=100, y=0, width=50, height=10)


def test_apply_mask_keeps_object_pixels_and_blackens_the_rest() -> None:
    image = np.full((HEIGHT, WIDTH, 3), (10, 20, 30), dtype=np.uint8)

    masked = apply_mask(image, left_half())

    assert masked.shape == image.shape
    assert tuple(masked[10, 10]) == (10, 20, 30)
    assert tuple(masked[10, 100]) == (0, 0, 0)


def test_mask_percent_is_the_share_of_object_pixels() -> None:
    assert mask_percent(left_half()) == pytest.approx(50.0)
    assert mask_percent(np.zeros((4, 4), dtype=np.uint8)) == 0


def test_compare_masks_gives_iou_precision_and_recall() -> None:
    # Found = left half, reference = top half: overlap is a quarter of the image.
    scores = compare_masks(left_half(), top_half())

    assert scores.iou == pytest.approx(1 / 3)  # 1/4 overlap over 3/4 union
    assert scores.precision == pytest.approx(0.5)  # half of what was found is right
    assert scores.recall == pytest.approx(0.5)  # half of the reference was found


def test_compare_identical_masks_is_perfect() -> None:
    scores = compare_masks(left_half(), left_half())

    assert (scores.iou, scores.precision, scores.recall) == (1, 1, 1)
