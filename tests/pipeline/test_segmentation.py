import cv2
import numpy as np
import pytest
from pydantic import ValidationError

from app.core.errors import InvalidRoiError, UnsupportedImageError
from app.core.marker import HsvRange
from app.core.segmentation import AdaptiveMethod, MaskOperation
from app.pipeline.image_pipeline import Roi
from app.pipeline.segmentation import (
    MaskParams,
    SegmentationMethod,
    SegmentationParams,
    run_segmentation,
)

WIDTH, HEIGHT = 120, 80
BACKGROUND = (200, 200, 200)  # light gray, BGR
RED = (0, 0, 220)  # H = 0: hue on the 179/0 border
DARK_GRAY = (60, 60, 60)
RED_RANGE = HsvRange(h_min=170, h_max=10, s_min=100, v_min=50)


def scene() -> np.ndarray:
    """Light background, a red square at x 10-39 and a dark gray one at x 70-99 (y 20-49)."""
    image = np.full((HEIGHT, WIDTH, 3), BACKGROUND, dtype=np.uint8)
    cv2.rectangle(image, (10, 20), (39, 49), RED, thickness=cv2.FILLED)
    cv2.rectangle(image, (70, 20), (99, 49), DARK_GRAY, thickness=cv2.FILLED)
    return image


SQUARE = 30 * 30  # pixels of one square


def test_default_params_find_dark_objects_with_otsu() -> None:
    result = run_segmentation(scene(), SegmentationParams())

    # Both squares are darker than the background (red: Y = 0.299 * 220 = 66).
    assert np.count_nonzero(result.mask) == 2 * SQUARE
    assert result.otsu_thresholds["first mask"] < 200
    assert result.mask.shape == (HEIGHT, WIDTH)


def test_masked_image_keeps_object_colors_and_blackens_the_background() -> None:
    result = run_segmentation(scene(), SegmentationParams())

    assert tuple(result.masked[30, 20]) == RED
    assert tuple(result.masked[5, 5]) == (0, 0, 0)


def test_manual_threshold_uses_the_given_value() -> None:
    params = SegmentationParams(
        first=MaskParams(method=SegmentationMethod.MANUAL, threshold=100, invert=True)
    )

    result = run_segmentation(scene(), params)

    assert np.count_nonzero(result.mask) == 2 * SQUARE
    assert result.otsu_thresholds == {}
    assert "threshold 100" in result.steps[0].name


def test_adaptive_threshold_is_available() -> None:
    params = SegmentationParams(
        first=MaskParams(
            method=SegmentationMethod.ADAPTIVE,
            invert=True,
            block_size=101,
            c=10,
            adaptive_method=AdaptiveMethod.MEAN,
        )
    )

    result = run_segmentation(scene(), params)

    assert result.mask[30, 20] == 255
    assert result.mask[5, 5] == 0


def test_hsv_range_through_zero_finds_only_the_red_object() -> None:
    params = SegmentationParams(first=MaskParams(method=SegmentationMethod.HSV, hsv=RED_RANGE))

    result = run_segmentation(scene(), params)

    assert np.count_nonzero(result.mask) == SQUARE
    assert result.mask[30, 20] == 255
    assert "two ranges joined with OR" in result.steps[0].name


def test_and_of_dark_and_not_red_gives_only_the_gray_object() -> None:
    # Dark objects (Otsu) AND NOT red (HSV with invert): only the gray square stays.
    params = SegmentationParams(
        first=MaskParams(method=SegmentationMethod.OTSU, invert=True),
        second=MaskParams(method=SegmentationMethod.HSV, hsv=RED_RANGE, invert=True),
        operation=MaskOperation.AND,
    )

    result = run_segmentation(scene(), params)

    assert np.count_nonzero(result.mask) == SQUARE
    assert result.mask[30, 80] == 255


def test_not_and_roi_are_applied_last() -> None:
    params = SegmentationParams(invert=True, roi=Roi(x=0, y=0, width=60, height=HEIGHT))

    result = run_segmentation(scene(), params)

    # NOT gives the background; the ROI keeps only its left half.
    assert result.mask[5, 5] == 255
    assert result.mask[30, 20] == 0  # red square: an object, so 0 after NOT
    assert result.mask[5, 100] == 0  # outside the ROI
    assert [step.name.split(" ")[0] for step in result.steps] == ["Otsu:", "NOT", "ROI"]


def test_each_step_reports_its_share_of_object_pixels() -> None:
    result = run_segmentation(scene(), SegmentationParams())

    assert result.steps[-1].white_percent == pytest.approx(100 * 2 * SQUARE / (WIDTH * HEIGHT))
    assert result.white_percent == result.steps[-1].white_percent


def test_hsv_on_a_gray_image_explains_the_problem() -> None:
    gray = cv2.cvtColor(scene(), cv2.COLOR_BGR2GRAY)
    params = SegmentationParams(first=MaskParams(method=SegmentationMethod.HSV))

    with pytest.raises(UnsupportedImageError, match="color image"):
        run_segmentation(gray, params)


def test_roi_outside_the_image_is_rejected() -> None:
    params = SegmentationParams(roi=Roi(x=100, y=0, width=50, height=10))

    with pytest.raises(InvalidRoiError):
        run_segmentation(scene(), params)


def test_a_plain_threshold_mask_marks_the_bright_pixels() -> None:
    params = SegmentationParams(first=MaskParams(method=SegmentationMethod.OTSU))

    result = run_segmentation(scene(), params)

    assert result.mask[5, 5] == 255  # the light background
    assert result.mask[30, 20] == 0


def test_out_of_range_parameters_are_rejected_by_validation() -> None:
    with pytest.raises(ValidationError):
        MaskParams(threshold=256)
    with pytest.raises(ValidationError):
        MaskParams(block_size=1)
