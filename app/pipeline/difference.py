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
    DifferenceFilter,
    amplify,
    filter_difference,
    find_blobs,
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
    # Median: the noise is made of isolated changed pixels (~6 %), which a median
    # removes completely; box / gaussian only spread it (88 % / 99.99 % of
    # pixels stay non-zero on the sample pair, median: 1 %, only the marks).
    filter: DifferenceFilter = DifferenceFilter.MEDIAN
    # 15 px: much more than one noise pixel and less than a searched mark (the
    # sample marks are ~35 px wide), so a mark keeps its shape. Odd: the window
    # needs a center pixel. At most 101: wider merges neighboring marks.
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
    raw: np.ndarray  # amplified difference before filtering, gray 128 = no change
    filtered: np.ndarray  # the same after the filter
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


# Below this a filtered difference counts as zero (float rounding of box / gaussian).
NO_CHANGE_LIMIT = 0.01


def nonzero_percent(values: np.ndarray) -> float:
    return mask_percent(np.abs(values) >= NO_CHANGE_LIMIT)


def run_difference(a: np.ndarray, b: np.ndarray, params: DifferenceParams) -> DifferenceResult:
    difference = signed_difference(a, b)
    filtered = filter_difference(difference, params.filter, params.window)
    brighter, darker = sign_masks(filtered, params.threshold)
    brighter = remove_small(brighter, params.min_area)
    darker = remove_small(darker, params.min_area)

    blobs = [SignedBlob(blob, +1) for blob in find_blobs(brighter, params.min_area)]
    blobs += [SignedBlob(blob, -1) for blob in find_blobs(darker, params.min_area)]
    blobs.sort(key=lambda signed: signed.blob.x)

    lower = int(np.count_nonzero(difference < 0))
    higher = int(np.count_nonzero(difference > 0))
    largest = float(np.abs(difference).max())
    window = f"{params.window} x {params.window}"
    steps = [
        f"gray(B) - gray(A) per pixel: {lower} pixels darker, {higher} brighter, "
        f"{difference.size - lower - higher} equal; largest difference {largest:g} levels",
        f"before the filter: {nonzero_percent(difference):.2f} % of pixels changed, "
        f"spread over the whole image (amplified x{params.gain:g} around gray 128)",
        f"after the {params.filter.value} filter {window}: "
        f"{nonzero_percent(filtered):.2f} % of pixels still changed",
        f"threshold +-{params.threshold:g}: {mask_percent(brighter):.2f} % brighter, "
        f"{mask_percent(darker):.2f} % darker (areas under {params.min_area} px removed)",
        f"{len(blobs)} marks found: {sum(s.sign > 0 for s in blobs)} brighter, "
        f"{sum(s.sign < 0 for s in blobs)} darker",
    ]
    return DifferenceResult(
        raw=amplify(difference, params.gain),
        filtered=amplify(filtered, params.gain),
        mask=combine_masks(brighter, darker, MaskOperation.OR),
        overlay=draw_overlay(b, brighter, darker),
        changed_percent=nonzero_percent(difference),
        blobs=blobs,
        steps=steps,
    )
