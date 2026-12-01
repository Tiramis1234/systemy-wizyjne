"""Difference of two images of the same scene: what changed, and in which direction.

Used e.g. to find marks hidden in a picture by changing pixels by only +-1
level: invisible to the eye, but exact in B - A.

Steps: signed difference (int, so -1 is not lost as in uint8) -> local mean,
which cancels random +-1 noise but keeps areas where most pixels changed the
same way -> threshold into a "brighter" and a "darker" mask -> blobs.
"""

from dataclasses import dataclass

import cv2
import numpy as np

from app.core.errors import InvalidParameterError
from app.core.image_types import require_uint8
from app.core.segmentation import MASK_ON

NO_CHANGE_GRAY = 128  # middle gray = difference 0 in the amplified view
UINT8_MAX = 255


def signed_difference(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """B - A per pixel as float32, averaged over the color channels.

    uint8 cannot hold negative values (0 - 1 would wrap to 255), so the images
    are converted to a signed type first. The channel mean keeps a change of all
    three channels by 1 equal to 1.
    """
    require_uint8(a, "Image difference")
    require_uint8(b, "Image difference")
    if a.shape != b.shape:
        raise InvalidParameterError(
            f"A and B must have the same size and channels, got {a.shape} and {b.shape}."
        )
    difference = b.astype(np.float32) - a.astype(np.float32)
    return difference.mean(axis=2) if difference.ndim == 3 else difference


def amplify(difference: np.ndarray, gain: float) -> np.ndarray:
    """Visible picture of a small difference: gray 128 = no change,
    brighter = B brighter, darker = B darker, scaled by gain."""
    shown = NO_CHANGE_GRAY + gain * difference
    return np.clip(np.rint(shown), 0, UINT8_MAX).astype(np.uint8)


def local_mean(difference: np.ndarray, window: int) -> np.ndarray:
    """Mean of the difference in a window x window square around each pixel.

    Random +-1 changes average out to about 0; an area where nearly every
    pixel changed by +1 stays close to +1.
    """
    if window < 1:
        raise InvalidParameterError(f"Window must be at least 1 px, got {window}.")
    return cv2.blur(difference, (window, window))


def sign_masks(mean: np.ndarray, threshold: float) -> tuple[np.ndarray, np.ndarray]:
    """Masks of the areas where B is brighter (mean > threshold) and darker (< -threshold)."""
    if threshold <= 0:
        raise InvalidParameterError(f"Threshold must be greater than 0, got {threshold}.")
    brighter = np.where(mean > threshold, MASK_ON, 0).astype(np.uint8)
    darker = np.where(mean < -threshold, MASK_ON, 0).astype(np.uint8)
    return brighter, darker


@dataclass(frozen=True)
class Blob:
    x: float  # center, in image pixels
    y: float
    area: int  # in pixels


def find_blobs(mask: np.ndarray, min_area: int) -> list[Blob]:
    """Separate white areas of the mask with at least min_area pixels, left to right."""
    # 8-connectivity: pixels touching only by a corner belong to the same blob.
    count, _, stats, centers = cv2.connectedComponentsWithStats(mask, connectivity=8)
    blobs = [
        Blob(x=float(centers[i][0]), y=float(centers[i][1]), area=int(stats[i, cv2.CC_STAT_AREA]))
        for i in range(1, count)  # label 0 is the background
        if stats[i, cv2.CC_STAT_AREA] >= min_area
    ]
    return sorted(blobs, key=lambda blob: blob.x)


def remove_small(mask: np.ndarray, min_area: int) -> np.ndarray:
    """The mask without white areas smaller than min_area pixels (leftover noise)."""
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    large = [i for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] >= min_area]
    return np.where(np.isin(labels, large), MASK_ON, 0).astype(np.uint8)
