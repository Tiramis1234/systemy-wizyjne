"""Difference of two images of the same scene: what changed, and in which direction.

Used e.g. to find marks hidden in a picture by changing pixels by only +-1
level: invisible to the eye, but exact in B - A.

Everything is compared on grayscale (Y = 0.299 R + 0.587 G + 0.114 B): one
brightness value per pixel, as in the brightness histograms.

Steps: signed difference (float, so -1 is not lost as in uint8) -> filter,
which removes random +-1 noise but keeps areas where most pixels changed the
same way -> threshold into a "brighter" and a "darker" mask -> blobs.
"""

from dataclasses import dataclass
from enum import StrEnum

import cv2
import numpy as np

from app.core.errors import InvalidParameterError
from app.core.histogram import channel_histogram
from app.core.image_types import require_uint8
from app.core.operations import to_grayscale
from app.core.segmentation import MASK_ON

NO_CHANGE_GRAY = 128  # middle gray = difference 0 in the amplified view
UINT8_MAX = 255


def check_pair(a: np.ndarray, b: np.ndarray) -> None:
    require_uint8(a, "Image comparison")
    require_uint8(b, "Image comparison")
    if a.shape[:2] != b.shape[:2]:
        raise InvalidParameterError(
            f"Reference and sample must have the same size, got "
            f"{a.shape[1]} x {a.shape[0]} and {b.shape[1]} x {b.shape[0]} px."
        )


def signed_difference(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """gray(B) - gray(A) per pixel, as float32.

    uint8 cannot hold negative values (0 - 1 would wrap to 255), so the gray
    images are converted to a signed type before subtracting.
    """
    check_pair(a, b)
    return to_grayscale(b).astype(np.float32) - to_grayscale(a).astype(np.float32)


def amplify(difference: np.ndarray, gain: float) -> np.ndarray:
    """Visible picture of a small difference: gray 128 = no change,
    brighter = B brighter, darker = B darker, scaled by gain."""
    shown = NO_CHANGE_GRAY + gain * difference
    return np.clip(np.rint(shown), 0, UINT8_MAX).astype(np.uint8)


class DifferenceFilter(StrEnum):
    BOX = "box"  # plain mean of the window
    GAUSSIAN = "gaussian"  # weighted mean, near pixels count more
    MEDIAN = "median"  # middle value of the window: ignores isolated pixels


# medianBlur works on uint8 only (for windows over 5), so the difference is
# shifted by 128 into 0-255 for it and back afterwards.
MEDIAN_OFFSET = 128


def filter_difference(difference: np.ndarray, method: DifferenceFilter, window: int) -> np.ndarray:
    """Remove random +-1 noise from the difference, keep areas changed in one direction.

    Box / gaussian: the noise averages out to about 0 but does not vanish.
    Median: a pixel takes the middle value of its window; isolated changed
    pixels (a few % of the window) never reach the middle, so they disappear
    completely, while an area where most pixels changed keeps its value.
    """
    if window < 1 or window % 2 == 0:
        raise InvalidParameterError(f"Filter window must be odd and at least 1, got {window}.")
    if method == DifferenceFilter.BOX:
        return cv2.blur(difference, (window, window))
    if method == DifferenceFilter.GAUSSIAN:
        # sigma 0: OpenCV computes it from the window size.
        return cv2.GaussianBlur(difference, (window, window), 0)
    # Differences beyond +-127 are clipped for the median (limitation, see above).
    shifted = np.clip(difference + MEDIAN_OFFSET, 0, UINT8_MAX).astype(np.uint8)
    return cv2.medianBlur(shifted, window).astype(np.float32) - MEDIAN_OFFSET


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


@dataclass(frozen=True)
class HistogramDifference:
    bins_different: int  # how many of the 256 gray levels have a different count
    largest_bin_difference: float  # percent of pixels, at the worst gray level
    largest_at: int  # that gray level
    moved_percent: float  # share of pixels that would have to change level
    identical: bool


def compare_histograms(a: np.ndarray, b: np.ndarray) -> HistogramDifference:
    """How the gray histograms of A and B differ (in percent of pixels).

    Equal histograms do not prove equal images (pixels can swap places), but
    different histograms prove that the images differ.
    """
    check_pair(a, b)
    histogram_a = np.array(channel_histogram(to_grayscale(a)))
    histogram_b = np.array(channel_histogram(to_grayscale(b)))
    differences = np.abs(histogram_b - histogram_a)
    largest_at = int(np.argmax(differences))
    return HistogramDifference(
        bins_different=int(np.count_nonzero(differences)),
        largest_bin_difference=float(differences[largest_at]),
        largest_at=largest_at,
        # Every moved pixel leaves one bin and enters another: counted twice.
        moved_percent=float(differences.sum() / 2),
        identical=not differences.any(),
    )


@dataclass(frozen=True)
class Probe:
    x: int  # top-left corner of the probed square
    y: int
    a: list[list[int]]  # gray values of A, rows of the square
    b: list[list[int]]
    difference: list[list[int]]  # B - A


def probe(a: np.ndarray, b: np.ndarray, x: int, y: int, radius: int) -> Probe:
    """Gray values of A and B in the same (2 * radius + 1) square around (x, y).

    The square is cut at the image border, so a point near the edge still works.
    """
    check_pair(a, b)
    height, width = a.shape[:2]
    if not (0 <= x < width and 0 <= y < height):
        raise InvalidParameterError(f"Point ({x}, {y}) is outside the image ({width} x {height}).")
    if radius < 0:
        raise InvalidParameterError(f"Radius must not be negative, got {radius}.")
    top, left = max(0, y - radius), max(0, x - radius)
    rows = slice(top, y + radius + 1)
    cols = slice(left, x + radius + 1)
    gray_a = to_grayscale(a)[rows, cols].astype(int)
    gray_b = to_grayscale(b)[rows, cols].astype(int)
    return Probe(
        x=left,
        y=top,
        a=gray_a.tolist(),
        b=gray_b.tolist(),
        difference=(gray_b - gray_a).tolist(),
    )
