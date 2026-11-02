"""Handling of image types shared by the color and tone methods."""

from collections.abc import Callable

import numpy as np

from app.core.errors import UnsupportedImageError


def require_uint8(image: np.ndarray, purpose: str) -> None:
    """The ranges and formulas of these methods are defined for 0-255 data only."""
    if image.dtype != np.uint8:
        raise UnsupportedImageError(f"{purpose} needs an 8-bit image, got {image.dtype}.")


def is_gray(image: np.ndarray) -> bool:
    return image.ndim == 2 or image.shape[2] == 1


def apply_to_color(image: np.ndarray, method: Callable[[np.ndarray], np.ndarray]) -> np.ndarray:
    """Run a method on the color data only: alpha holds transparency, not brightness."""
    if image.ndim == 3 and image.shape[2] == 4:
        return np.dstack((method(image[:, :, :3]), image[:, :, 3]))
    return method(image)
