"""Segmentation runner: parameters, the order of steps and the explanation.

Order of steps:
  first mask -> (second mask, joined with AND / OR) -> NOT -> restriction to ROI
NOT comes after joining, so it can invert the joined result (e.g. "everything
that is neither dark nor red"); each mask can also be inverted on its own.
The ROI is last, so nothing outside it can come back through NOT or OR.

Segmentation works on the pipeline result, so the P02 geometry and the P03
tone correction / equalization can prepare the image first.
"""

from dataclasses import dataclass, field
from enum import StrEnum

import numpy as np
from pydantic import BaseModel, Field

from app.core.channels import UINT8_MAX
from app.core.marker import HsvRange, hsv_in_range
from app.core.segmentation import (
    AdaptiveMethod,
    MaskOperation,
    apply_mask,
    combine_masks,
    invert_mask,
    mask_percent,
    restrict_to_roi,
    threshold_adaptive,
    threshold_manual,
    threshold_otsu,
)
from app.pipeline.image_pipeline import Roi


class SegmentationMethod(StrEnum):
    MANUAL = "manual"
    OTSU = "otsu"
    ADAPTIVE = "adaptive"
    HSV = "hsv"


class MaskParams(BaseModel):
    """One mask: the method and its parameters (each method uses only its own)."""

    # Otsu needs no value from the user, so it is the safest start on a new image.
    method: SegmentationMethod = SegmentationMethod.OTSU
    # False: thresholds mark pixels brighter than the threshold (cv2.THRESH_BINARY),
    # HSV marks pixels inside the range. True swaps them (NOT of this mask).
    invert: bool = False
    # Manual threshold: the middle of 0-255, a neutral starting point.
    threshold: int = Field(default=128, ge=0, le=UINT8_MAX)
    # Adaptive: the block must be larger than the objects, or their flat inside
    # equals the local mean and is lost. 201 > the largest sample object (the ring,
    # 176 px wide); measured IoU 1.00 on bazowy and cien (see the P05 report).
    # Odd and >= 3 is checked in core. 1001 > the side of the sample images: a
    # larger block cannot change anything more.
    block_size: int = Field(default=201, ge=3, le=1001)
    # Pixel is an object when it is darker than the local mean by more than C.
    # 10 ignores small brightness noise and keeps objects at least 10 levels darker.
    # The full 8-bit range each way: beyond it the result does not change.
    c: float = Field(default=10, ge=-UINT8_MAX, le=UINT8_MAX)
    # Mean: every neighbor counts the same, so the threshold is the plain local
    # background level. Gaussian needed C 5 to match it on the samples.
    adaptive_method: AdaptiveMethod = AdaptiveMethod.MEAN
    # Defaults of HsvRange: a blue object (see app/core/marker.py).
    hsv: HsvRange = HsvRange()


class SegmentationParams(BaseModel):
    """All segmentation parameters; the defaults find dark objects with Otsu."""

    # Inverted, because the sample scenes have dark objects on a light background.
    first: MaskParams = MaskParams(invert=True)
    second: MaskParams | None = None  # None = only the first mask
    # OR by default: a second mask usually adds objects the first one missed.
    operation: MaskOperation = MaskOperation.OR
    invert: bool = False  # NOT of the final mask
    roi: Roi | None = None  # None = whole image


class SegmentationStep(BaseModel):
    """One step and the share of object pixels after it, shown to the user."""

    name: str
    white_percent: float


@dataclass
class SegmentationResult:
    mask: np.ndarray
    masked: np.ndarray  # the image with the mask applied
    steps: list[SegmentationStep]
    # Thresholds computed by Otsu, e.g. {"first mask": 125}; empty when not used.
    otsu_thresholds: dict[str, int] = field(default_factory=dict)

    @property
    def white_percent(self) -> float:
        return self.steps[-1].white_percent


def describe_hsv(hsv: HsvRange) -> str:
    hue = f"H {hsv.h_min}-{hsv.h_max}"
    if hsv.h_min > hsv.h_max:
        hue = f"H {hsv.h_min}-179 and 0-{hsv.h_max} (two ranges joined with OR)"
    return f"{hue}, S {hsv.s_min}-{hsv.s_max}, V {hsv.v_min}-{hsv.v_max}"


def make_mask(image: np.ndarray, params: MaskParams) -> tuple[np.ndarray, str, int | None]:
    """The mask, a description of how it was made and the Otsu threshold (if used)."""
    side = "darker" if params.invert else "brighter"
    if params.method == SegmentationMethod.MANUAL:
        mask = threshold_manual(image, params.threshold, params.invert)
        return mask, f"manual: threshold {params.threshold}, objects {side}", None
    if params.method == SegmentationMethod.OTSU:
        mask, threshold = threshold_otsu(image, params.invert)
        return mask, f"Otsu: threshold {threshold} computed, objects {side}", threshold
    if params.method == SegmentationMethod.ADAPTIVE:
        mask = threshold_adaptive(
            image, params.block_size, params.c, params.adaptive_method, params.invert
        )
        name = (
            f"adaptive ({params.adaptive_method.value}): block {params.block_size}, "
            f"C {params.c:g}, objects {side} than local mean - C"
        )
        return mask, name, None
    mask = hsv_in_range(image, params.hsv)
    name = f"HSV inRange: {describe_hsv(params.hsv)}"
    if params.invert:
        return invert_mask(mask), f"{name}, inverted (outside the range)", None
    return mask, name, None


def run_segmentation(image: np.ndarray, params: SegmentationParams) -> SegmentationResult:
    steps: list[SegmentationStep] = []
    otsu_thresholds: dict[str, int] = {}

    def add_step(name: str, mask: np.ndarray) -> None:
        steps.append(SegmentationStep(name=name, white_percent=mask_percent(mask)))

    mask, name, threshold = make_mask(image, params.first)
    add_step(name, mask)
    if threshold is not None:
        otsu_thresholds["first mask"] = threshold

    if params.second is not None:
        second, name, threshold = make_mask(image, params.second)
        add_step(f"second mask - {name}", second)
        if threshold is not None:
            otsu_thresholds["second mask"] = threshold
        mask = combine_masks(mask, second, params.operation)
        add_step(f"{params.operation.value.upper()} of the two masks", mask)

    if params.invert:
        mask = invert_mask(mask)
        add_step("NOT of the mask", mask)

    if params.roi is not None:
        roi = params.roi
        mask = restrict_to_roi(mask, roi.x, roi.y, roi.width, roi.height)
        add_step(f"ROI x={roi.x}, y={roi.y}, {roi.width} x {roi.height} px", mask)

    return SegmentationResult(
        mask=mask,
        masked=apply_mask(image, mask),
        steps=steps,
        otsu_thresholds=otsu_thresholds,
    )
