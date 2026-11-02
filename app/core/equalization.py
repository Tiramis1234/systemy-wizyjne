"""Histogram equalization: global (equalizeHist) and local (CLAHE).

A color image is equalized on the L channel of Lab only, and a and b are kept.
Equalizing B, G and R separately would change their proportions and so the
colors. A one-channel image is equalized directly.
"""

from collections.abc import Callable

import cv2
import numpy as np

from app.core.errors import InvalidParameterError
from app.core.image_types import apply_to_color, is_gray, require_uint8


def on_lightness(image: np.ndarray, method: Callable[[np.ndarray], np.ndarray]) -> np.ndarray:
    """Run a method on the brightness of the image and rebuild the same image type."""

    def on_color(color: np.ndarray) -> np.ndarray:
        if is_gray(color):
            return method(color)
        lightness, a, b = cv2.split(cv2.cvtColor(color, cv2.COLOR_BGR2LAB))
        return cv2.cvtColor(cv2.merge([method(lightness), a, b]), cv2.COLOR_LAB2BGR)

    return apply_to_color(image, on_color)


def equalize_global(image: np.ndarray) -> np.ndarray:
    """One mapping for the whole image, spreading its most frequent values apart."""
    require_uint8(image, "Histogram equalization")
    return on_lightness(image, cv2.equalizeHist)


def equalize_clahe(
    image: np.ndarray, clip_limit: float, tile_width: int, tile_height: int
) -> np.ndarray:
    """A separate mapping per tile, with histogram bins limited to clip_limit.

    The limit keeps flat areas from having their noise amplified without bound.
    Mappings of neighboring tiles are interpolated, so the tile borders do not show.
    """
    require_uint8(image, "CLAHE")
    if clip_limit <= 0:
        raise InvalidParameterError(f"CLAHE clip limit must be greater than 0, got {clip_limit}.")
    if tile_width < 1 or tile_height < 1:
        raise InvalidParameterError(
            f"CLAHE grid must be at least 1 x 1, got {tile_width} x {tile_height}."
        )
    height, width = image.shape[:2]
    if tile_width > width or tile_height > height:
        raise InvalidParameterError(
            f"CLAHE grid {tile_width} x {tile_height} is larger than the image "
            f"({width} x {height} px)."
        )
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(tile_width, tile_height))
    return on_lightness(image, clahe.apply)
