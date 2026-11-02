"""Checks of the image type shared by the color and tone methods."""

import numpy as np

from app.core.errors import UnsupportedImageError


def require_uint8(image: np.ndarray, purpose: str) -> None:
    """The ranges and formulas of these methods are defined for 0-255 data only."""
    if image.dtype != np.uint8:
        raise UnsupportedImageError(f"{purpose} needs an 8-bit image, got {image.dtype}.")


def is_gray(image: np.ndarray) -> bool:
    return image.ndim == 2 or image.shape[2] == 1
