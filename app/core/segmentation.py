"""Segmentation: binary masks that separate objects from the background.

Every method returns a mask: a one-channel uint8 image with 255 where the pixel
belongs to the object and 0 elsewhere (the format cv2.inRange, cv2.threshold
and the bitwise operations use).

Thresholding works on brightness, so a color image is converted to grayscale
first. "invert" swaps the two classes: objects darker than the background need
it, because cv2.THRESH_BINARY marks the bright pixels.
"""

from enum import StrEnum

import cv2
import numpy as np

from app.core.errors import InvalidParameterError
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
