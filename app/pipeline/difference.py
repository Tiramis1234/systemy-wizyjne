"""Difference of the stored inputs A and B: parameters, steps and the explanation.

A is the reference, B the image checked against it, so a positive value means
"B is brighter here" (the same sign as the mean difference in the comparison).
"""

from dataclasses import dataclass

import cv2
import numpy as np
from pydantic import BaseModel, Field

from app.core.difference import (
    Blob,
    amplify,
    find_blobs,
    local_mean,
    remove_small,
    sign_masks,
    signed_difference,
)
from app.core.segmentation import MaskOperation, combine_masks, mask_percent


class DifferenceParams(BaseModel):
    # 64: a change of +-1 becomes 128 +- 64, clearly visible; +-2 reaches 0 / 255,
    # so differences of 1 and 2 levels are still told apart. Up to 127: then
    # already +-1 fills the whole 0-255 range.
    gain: float = Field(default=64, gt=0, le=127)
    # 15 px: much more than one noise pixel (random +-1 averages out over 225
    # pixels) and less than a searched mark (the sample marks are ~35 px wide),
    # so a mark keeps its shape. At most 101: wider merges neighboring marks.
    window: int = Field(default=15, ge=1, le=101)
    # 0.5: more than half of the window changed in the same direction. Random
    # noise stays near 0, a mark where nearly every pixel changed is near 1.
    threshold: float = Field(default=0.5, gt=0, le=255)
    # 50 px: drops leftover noise spots; a 35 px mark has about 960 px.
    min_area: int = Field(default=50, ge=1)


@dataclass
class SignedBlob:
    blob: Blob
    sign: int  # +1: B brighter, -1: B darker


@dataclass
class DifferenceResult:
    amplified: np.ndarray  # gray 128 = no change
    mask: np.ndarray  # changed areas, both directions
    overlay: np.ndarray  # B with brighter areas green and darker ones red
    changed_percent: float  # share of pixels that differ at all
    blobs: list[SignedBlob]
    steps: list[str]


# BGR overlay colors: green = brighter in B, red = darker in B.
BRIGHTER_COLOR = (0, 200, 0)
DARKER_COLOR = (0, 0, 220)
# 0.6: the color is clear, the image under it is still recognizable.
OVERLAY_OPACITY = 0.6


def draw_overlay(image: np.ndarray, brighter: np.ndarray, darker: np.ndarray) -> np.ndarray:
    base = image if image.ndim == 3 else cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    base = base[:, :, :3]
    colored = base.copy()
    colored[brighter > 0] = BRIGHTER_COLOR
    colored[darker > 0] = DARKER_COLOR
    return cv2.addWeighted(colored, OVERLAY_OPACITY, base, 1 - OVERLAY_OPACITY, 0)


def run_difference(a: np.ndarray, b: np.ndarray, params: DifferenceParams) -> DifferenceResult:
    difference = signed_difference(a, b)
    changed = np.where(difference != 0, 255, 0).astype(np.uint8)
    mean = local_mean(difference, params.window)
    brighter, darker = sign_masks(mean, params.threshold)
    brighter = remove_small(brighter, params.min_area)
    darker = remove_small(darker, params.min_area)

    blobs = [SignedBlob(blob, +1) for blob in find_blobs(brighter, params.min_area)]
    blobs += [SignedBlob(blob, -1) for blob in find_blobs(darker, params.min_area)]
    blobs.sort(key=lambda signed: signed.blob.x)

    largest = float(np.abs(difference).max())
    steps = [
        f"B - A per pixel: {mask_percent(changed):.2f} % of pixels differ, "
        f"largest difference {largest:g} levels",
        f"amplified x{params.gain:g} around gray 128 (darker = B darker)",
        f"mean in a {params.window} x {params.window} window: random +-1 cancels out",
        f"threshold +-{params.threshold:g}: {mask_percent(brighter):.2f} % brighter, "
        f"{mask_percent(darker):.2f} % darker (areas under {params.min_area} px removed)",
        f"{len(blobs)} marks found: {sum(s.sign > 0 for s in blobs)} brighter, "
        f"{sum(s.sign < 0 for s in blobs)} darker",
    ]
    return DifferenceResult(
        amplified=amplify(difference, params.gain),
        mask=combine_masks(brighter, darker, MaskOperation.OR),
        overlay=draw_overlay(b, brighter, darker),
        changed_percent=mask_percent(changed),
        blobs=blobs,
        steps=steps,
    )
