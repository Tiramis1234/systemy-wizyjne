"""Tonal correction: gamma, contrast and brightness of an 8-bit image.

Formula, in this order, for every channel value I in 0-255:

    O = contrast * 255 * (I / 255) ** gamma + brightness

Gamma comes first because the power needs values in 0-1, which is guaranteed
only before the other corrections. Calculations are done in float32, and the
only clip to 0-255 is at the very end: no value is lost between the steps, and
uint8 arithmetic cannot wrap around (250 + 20 giving 14).
"""

import numpy as np

from app.core.errors import InvalidParameterError
from app.core.image_types import apply_to_color, require_uint8

UINT8_MAX = 255


def adjust_tone(image: np.ndarray, gamma: float, contrast: float, brightness: float) -> np.ndarray:
    """gamma < 1 brightens and gamma > 1 darkens, because (I / 255) is at most 1."""
    require_uint8(image, "Tonal correction")
    if gamma <= 0:
        raise InvalidParameterError(f"Gamma must be greater than 0, got {gamma}.")

    def correct(color: np.ndarray) -> np.ndarray:
        normalized = color.astype(np.float32) / UINT8_MAX
        corrected = contrast * UINT8_MAX * normalized**gamma + brightness
        # rint, not truncation: 127.75 should become 128, not 127.
        return np.clip(np.rint(corrected), 0, UINT8_MAX).astype(np.uint8)

    return apply_to_color(image, correct)
