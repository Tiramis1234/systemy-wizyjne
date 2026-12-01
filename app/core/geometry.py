"""Geometric transformations: cropping, flips, rotations, scaling, translation.

Pure functions working on numpy arrays. Each returns a new image and never
modifies its input. Background colors are given in BGR, like OpenCV images.
"""

import math
from enum import IntEnum, StrEnum

import cv2
import numpy as np

from app.core.errors import InvalidParameterError, InvalidRoiError, OutputTooLargeError
from app.core.operations import to_grayscale

BGR = tuple[int, int, int]


def check_roi(image: np.ndarray, x: int, y: int, width: int, height: int) -> None:
    """The ROI must be non-empty and lie entirely inside the image."""
    if width < 1 or height < 1:
        raise InvalidRoiError(f"ROI is empty: {width} x {height} px. Select a larger area.")
    image_height, image_width = image.shape[:2]
    if x < 0 or y < 0 or x + width > image_width or y + height > image_height:
        raise InvalidRoiError(
            f"ROI x={x}, y={y}, {width} x {height} px goes outside the image "
            f"({image_width} x {image_height} px)."
        )


def crop(image: np.ndarray, x: int, y: int, width: int, height: int) -> np.ndarray:
    """Cut out the rectangle with top-left corner (x, y), in image pixels.

    The ROI must lie entirely inside the image: silently clipping it would give
    a result of a different size than the user asked for.
    """
    check_roi(image, x, y, width, height)
    # Slicing gives a view into the input; the copy makes the result independent.
    return image[y : y + height, x : x + width].copy()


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


class CanvasMode(StrEnum):
    SAME = "same"  # output has the input size; rotated-out corners are cut off
    EXPANDED = "expanded"  # output grows so the whole rotated image fits


# Bilinear interpolation for rotation by any angle: smooth edges at a low cost.
# Nearest neighbour would leave jagged edges; cubic is slower and adds overshoot.
ROTATION_INTERPOLATION = cv2.INTER_LINEAR

# Digits kept before rounding a computed size up. cos(90 deg) in floating point
# is 6e-17, not 0, so 420 * sin(90) + 640 * cos(90) = 420.00000000000006 and a
# plain ceil would give 421. Rounding to 6 digits first removes that noise.
SIZE_DECIMALS = 6


def border_value(background: BGR, channels: int) -> tuple[int, ...]:
    """Background color in the format of the image it fills."""
    if channels == 1:
        # The same luminance weights as the grayscale operation.
        pixel = np.array([[background]], dtype=np.uint8)
        return (int(to_grayscale(pixel)[0, 0]),)
    if channels == 4:
        return (*background, 255)  # alpha 255: an opaque background
    return background


def channel_count(image: np.ndarray) -> int:
    return 1 if image.ndim == 2 else image.shape[2]


def rotated_size(width: int, height: int, angle: float, canvas: CanvasMode) -> tuple[int, int]:
    """(width, height) of the result of rotate(), computed without rotating."""
    if canvas == CanvasMode.SAME:
        return width, height
    cos = abs(math.cos(math.radians(angle)))
    sin = abs(math.sin(math.radians(angle)))
    # Bounding box of the rotated rectangle, rounded up so no corner is cut off.
    new_width = math.ceil(round(width * cos + height * sin, SIZE_DECIMALS))
    new_height = math.ceil(round(width * sin + height * cos, SIZE_DECIMALS))
    return new_width, new_height


def rotate(image: np.ndarray, angle: float, canvas: CanvasMode, background: BGR) -> np.ndarray:
    """Rotate clockwise by angle degrees around the image center."""
    if angle == 0:
        return image.copy()
    height, width = image.shape[:2]
    # Center of the middle pixel; with (width / 2, height / 2) a turn by 180
    # degrees would shift the image by one pixel.
    center = ((width - 1) / 2, (height - 1) / 2)
    # OpenCV turns counterclockwise for positive angles; the minus makes positive
    # angles clockwise, the same direction as the 90/180/270 turns.
    matrix = cv2.getRotationMatrix2D(center, -angle, 1.0)

    new_width, new_height = rotated_size(width, height, angle, canvas)
    # On a bigger canvas the rotated image is moved so its center lands on the
    # new center (the last matrix column is the translation).
    matrix[0, 2] += (new_width - width) / 2
    matrix[1, 2] += (new_height - height) / 2

    return cv2.warpAffine(
        image,
        matrix,
        (new_width, new_height),
        flags=ROTATION_INTERPOLATION,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=border_value(background, channel_count(image)),
    )


class ScaleMode(StrEnum):
    FACTOR = "factor"  # both sides multiplied by the same factor
    SIZE = "size"  # exact width and height of the result


class Interpolation(StrEnum):
    NEAREST = "nearest"
    LINEAR = "linear"
    AREA = "area"


# NEAREST copies the closest source pixel (no new values, blocky/jagged lines).
# LINEAR mixes the 4 nearest pixels (smooth, but thin lines get blurred).
# AREA averages all source pixels covered by a result pixel: best for shrinking;
# when enlarging OpenCV makes it behave almost like NEAREST.
INTERPOLATION_FLAGS = {
    Interpolation.NEAREST: cv2.INTER_NEAREST,
    Interpolation.LINEAR: cv2.INTER_LINEAR,
    Interpolation.AREA: cv2.INTER_AREA,
}


def scaled_size(
    width: int,
    height: int,
    mode: ScaleMode,
    factor: float,
    target_width: int | None,
    target_height: int | None,
) -> tuple[int, int]:
    """(width, height) of the scaled result, validated, computed without scaling."""
    if mode == ScaleMode.SIZE:
        if target_width is None or target_height is None:
            raise InvalidParameterError("Scaling to a size needs both width and height.")
        new_width, new_height = target_width, target_height
    else:
        if factor <= 0:
            raise InvalidParameterError(f"Scale factor must be greater than 0, got {factor}.")
        new_width, new_height = round(width * factor), round(height * factor)
    check_positive_size(new_width, new_height)
    return new_width, new_height


def check_positive_size(width: int, height: int) -> None:
    if width < 1 or height < 1:
        raise InvalidParameterError(
            f"Result size must be at least 1 x 1 px, got {width} x {height} px "
            f"(a side of 0 px or less)."
        )


def check_output_size(width: int, height: int, max_side: int, max_pixels: int) -> None:
    """Refuse a result size over the limits, before any memory is used for it."""
    if width > max_side or height > max_side or width * height > max_pixels:
        raise OutputTooLargeError(
            f"Result would be {width} x {height} px ({width * height / 1e6:.1f} Mpx); "
            f"the limit is {max_side} px per side and {max_pixels / 1e6:.0f} Mpx."
        )


def scale(image: np.ndarray, width: int, height: int, interpolation: Interpolation) -> np.ndarray:
    check_positive_size(width, height)
    return cv2.resize(image, (width, height), interpolation=INTERPOLATION_FLAGS[interpolation])


def translate(image: np.ndarray, dx: int, dy: int, background: BGR) -> np.ndarray:
    """Shift by dx px to the right and dy px down; the size stays the same.

    Places the image moved away from are filled with the background color.
    """
    if dx == 0 and dy == 0:
        return image.copy()
    height, width = image.shape[:2]
    # Affine matrix of a pure shift: x' = x + dx, y' = y + dy.
    matrix = np.float32([[1, 0, dx], [0, 1, dy]])
    # Whole-pixel shift: every result pixel maps exactly onto a source pixel,
    # so nearest neighbour copies values without any blurring.
    return cv2.warpAffine(
        image,
        matrix,
        (width, height),
        flags=cv2.INTER_NEAREST,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=border_value(background, channel_count(image)),
    )
