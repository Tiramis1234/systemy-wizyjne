"""Segmentation: binary masks that separate objects from the background.

Every method returns a mask: a one-channel uint8 image with 255 where the pixel
belongs to the object and 0 elsewhere (the format cv2.inRange, cv2.threshold
and the bitwise operations use).

Thresholding works on brightness, so a color image is converted to grayscale
first. "invert" swaps the two classes: objects darker than the background need
it, because cv2.THRESH_BINARY marks the bright pixels.
"""

from dataclasses import dataclass
from enum import StrEnum

import cv2
import numpy as np

from app.core.errors import InvalidParameterError
from app.core.geometry import check_roi
from app.core.image_types import require_uint8
from app.core.operations import to_grayscale

MASK_ON = 255  # value of an object pixel in a mask


class AdaptiveMethod(StrEnum):
    MEAN = "mean"  # plain mean of the neighborhood
    GAUSSIAN = "gaussian"  # weighted mean: near pixels count more than far ones


ADAPTIVE_FLAGS = {
    AdaptiveMethod.MEAN: cv2.ADAPTIVE_THRESH_MEAN_C,
    AdaptiveMethod.GAUSSIAN: cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
}


def to_gray(image: np.ndarray, purpose: str) -> np.ndarray:
    require_uint8(image, purpose)
    return to_grayscale(image)


def binary_type(invert: bool) -> int:
    # BINARY: value > threshold -> 255. BINARY_INV: value > threshold -> 0.
    return cv2.THRESH_BINARY_INV if invert else cv2.THRESH_BINARY


def threshold_manual(image: np.ndarray, threshold: int, invert: bool) -> np.ndarray:
    """One threshold chosen by the user: pixel > threshold -> 255 (or 0 when inverted)."""
    gray = to_gray(image, "Thresholding")
    _, mask = cv2.threshold(gray, threshold, MASK_ON, binary_type(invert))
    return mask


def threshold_otsu(image: np.ndarray, invert: bool) -> tuple[np.ndarray, int]:
    """Threshold computed from the histogram; returns the mask and the threshold.

    Otsu tries every threshold and keeps the one that makes the two classes
    (below / above) as compact as possible: the smallest weighted sum of their
    variances. It works when the histogram has two clear peaks; one threshold
    is still used for the whole image.
    """
    gray = to_gray(image, "Otsu thresholding")
    # The threshold argument (0) is ignored: THRESH_OTSU computes its own.
    threshold, mask = cv2.threshold(gray, 0, MASK_ON, binary_type(invert) | cv2.THRESH_OTSU)
    return mask, int(threshold)


def threshold_adaptive(
    image: np.ndarray, block_size: int, c: float, method: AdaptiveMethod, invert: bool
) -> np.ndarray:
    """A separate threshold for every pixel: mean of its block_size x block_size
    neighborhood minus c.

    This follows slow changes of lighting (a shadow, a gradient), which one global
    threshold cannot. Limitation: inside a uniform area larger than the block the
    pixel equals its local mean, so large flat objects are found only near their
    edges; the block must be larger than the objects.
    """
    gray = to_gray(image, "Adaptive thresholding")
    # OpenCV needs a center pixel (odd size) and at least one neighbor on each side.
    if block_size < 3 or block_size % 2 == 0:
        raise InvalidParameterError(
            f"Adaptive block size must be odd and at least 3, got {block_size}."
        )
    return cv2.adaptiveThreshold(
        gray, MASK_ON, ADAPTIVE_FLAGS[method], binary_type(invert), block_size, c
    )


# --- mask logic, ROI and the masked image -------------------------------------------


class MaskOperation(StrEnum):
    AND = "and"  # object only where both masks say so: narrows the result
    OR = "or"  # object where either mask says so: joins two results


def check_same_size(first: np.ndarray, second: np.ndarray) -> None:
    if first.shape[:2] != second.shape[:2]:
        raise InvalidParameterError(
            f"Masks must have the same size, got {first.shape[1]} x {first.shape[0]} "
            f"and {second.shape[1]} x {second.shape[0]} px."
        )


def combine_masks(first: np.ndarray, second: np.ndarray, operation: MaskOperation) -> np.ndarray:
    """Pixel by pixel: AND = both 255, OR = at least one 255."""
    check_same_size(first, second)
    if operation == MaskOperation.AND:
        return cv2.bitwise_and(first, second)
    return cv2.bitwise_or(first, second)


def invert_mask(mask: np.ndarray) -> np.ndarray:
    """NOT: 255 -> 0 and 0 -> 255, so the background becomes the object."""
    return cv2.bitwise_not(mask)


def restrict_to_roi(mask: np.ndarray, x: int, y: int, width: int, height: int) -> np.ndarray:
    """Clear the mask outside the rectangle; the mask keeps its size.

    Done as AND with a mask that is 255 only inside the ROI, so the result can
    still be laid over the full image (unlike cropping).
    """
    check_roi(mask, x, y, width, height)
    roi_mask = np.zeros_like(mask)
    roi_mask[y : y + height, x : x + width] = MASK_ON
    return cv2.bitwise_and(mask, roi_mask)


def apply_mask(image: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """The image where the mask is 255, black elsewhere: what the mask extracted."""
    check_same_size(image, mask)
    # bitwise_and of the image with itself is the image; mask= limits it to the object.
    return cv2.bitwise_and(image, image, mask=mask)


def mask_percent(mask: np.ndarray) -> float:
    """Share of object pixels in the mask, in percent."""
    return 100 * np.count_nonzero(mask) / mask.size


@dataclass(frozen=True)
class MaskScores:
    """How well a mask matches a reference mask (all values 0-1, 1 = perfect)."""

    iou: float  # overlap / union: penalizes both missed and extra pixels
    precision: float  # share of the found pixels that are really the object
    recall: float  # share of the object that was found


def ratio(part: int, whole: int) -> float:
    # An empty denominator (nothing found / empty reference) counts as 0.
    return part / whole if whole else 0.0


def compare_masks(found: np.ndarray, reference: np.ndarray) -> MaskScores:
    check_same_size(found, reference)
    found_on = found > 0
    reference_on = reference > 0
    overlap = int(np.count_nonzero(found_on & reference_on))
    union = int(np.count_nonzero(found_on | reference_on))
    return MaskScores(
        iou=ratio(overlap, union),
        precision=ratio(overlap, int(np.count_nonzero(found_on))),
        recall=ratio(overlap, int(np.count_nonzero(reference_on))),
    )
