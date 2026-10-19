"""Geometric transformations: flips and rotations.

Pure functions working on numpy arrays. Each returns a new image and never
modifies its input.
"""

from enum import IntEnum, StrEnum

import cv2
import numpy as np


class FlipMode(StrEnum):
    NONE = "none"
    HORIZONTAL = "horizontal"  # mirror left <-> right
    VERTICAL = "vertical"  # mirror top <-> bottom
    BOTH = "both"  # both mirrors = rotation by 180 degrees


# cv2.flip flipCode: 1 flips around the vertical axis (left <-> right),
# 0 around the horizontal axis (top <-> bottom), -1 around both.
FLIP_CODES = {
    FlipMode.HORIZONTAL: 1,
    FlipMode.VERTICAL: 0,
    FlipMode.BOTH: -1,
}


class QuarterTurn(IntEnum):
    """Clockwise rotation by a multiple of 90 degrees (value = angle)."""

    NONE = 0
    CW_90 = 90
    CW_180 = 180
    CW_270 = 270


# cv2.rotate is exact for multiples of 90 degrees: it only rearranges pixels,
# with no interpolation and no background, unlike warpAffine.
ROTATE_CODES = {
    QuarterTurn.CW_90: cv2.ROTATE_90_CLOCKWISE,
    QuarterTurn.CW_180: cv2.ROTATE_180,
    QuarterTurn.CW_270: cv2.ROTATE_90_COUNTERCLOCKWISE,
}


def flip(image: np.ndarray, mode: FlipMode) -> np.ndarray:
    if mode == FlipMode.NONE:
        return image.copy()
    return cv2.flip(image, FLIP_CODES[mode])


def rotate_quarter(image: np.ndarray, turn: QuarterTurn) -> np.ndarray:
    if turn == QuarterTurn.NONE:
        return image.copy()
    return cv2.rotate(image, ROTATE_CODES[turn])
