"""Color marker: find an object of a chosen color and report where it is.

Steps: BGR -> HSV, keep the pixels inside an HSV range (binary mask), clean the
mask, take the largest blob and use its center as the marker position.

HSV is used instead of BGR because the color type (hue) is one number there, so
"blue" stays a simple range even when the lighting gets brighter or darker
(that mostly changes V, a little S, and hardly H).
"""

from dataclasses import dataclass

import cv2
import numpy as np
from pydantic import BaseModel, Field

from app.core.channels import HUE_MAX, UINT8_MAX
from app.core.errors import InvalidParameterError, UnsupportedImageError
from app.core.image_types import is_gray, require_uint8

# Side of the square used to clean the mask. Opening with a 5x5 square removes
# blobs narrower than 5 px (sensor noise, tiny reflections) and keeps the marker,
# which is tens of pixels wide in a camera frame.
OPENING_KERNEL_SIZE = 5


class HsvRange(BaseModel):
    """Pixels with min <= value <= max in all three channels belong to the marker.

    Hue is circular, so h_min > h_max means a range that passes through 0,
    e.g. 170..10 for red (170-179 and 0-10).
    The defaults describe a blue marker.
    """

    # Blue is 240 degrees; OpenCV stores degrees / 2, so pure blue is H = 120.
    # +-20 around it (200-280 degrees) covers blue from slightly cyan to slightly
    # violet without reaching green (H = 60) or red (H = 0).
    h_min: int = Field(default=100, ge=0, le=HUE_MAX)
    h_max: int = Field(default=140, ge=0, le=HUE_MAX)
    # Below S = 80 the color is washed out: white walls and gray objects have a
    # random hue, so they must be rejected by saturation.
    s_min: int = Field(default=80, ge=0, le=UINT8_MAX)
    s_max: int = Field(default=UINT8_MAX, ge=0, le=UINT8_MAX)
    # Below V = 50 the pixel is nearly black and its hue is noise.
    v_min: int = Field(default=50, ge=0, le=UINT8_MAX)
    v_max: int = Field(default=UINT8_MAX, ge=0, le=UINT8_MAX)


class HsvTolerance(BaseModel):
    """How far from the clicked color a pixel may be and still count as the marker."""

    # +-10 in H is +-20 degrees: enough for the hue differences across one
    # object, too little to reach a neighboring color (blue to cyan is 30).
    # At most 89, so the range (2 * h + 1 values) never covers the whole circle.
    h: int = Field(default=10, ge=0, le=89)
    # S and V change much more than H with lighting and shadows on the object
    # itself, so their tolerance is several times wider.
    s: int = Field(default=60, ge=0, le=UINT8_MAX)
    v: int = Field(default=60, ge=0, le=UINT8_MAX)


@dataclass(frozen=True)
class MarkerDetection:
    x: float  # center, in pixels of the image
    y: float
    area: float  # in pixels


def to_hsv(image: np.ndarray, purpose: str) -> np.ndarray:
    require_uint8(image, purpose)
    if is_gray(image):
        raise UnsupportedImageError(f"{purpose} needs a color image (a gray one has no hue).")
    # [:, :, :3] drops an alpha channel if there is one.
    return cv2.cvtColor(image[:, :, :3], cv2.COLOR_BGR2HSV)


def range_from_sample(
    image: np.ndarray, x: int, y: int, radius: int, tolerance: HsvTolerance
) -> HsvRange:
    """HSV range around the color of the pixels near (x, y), e.g. a clicked marker.

    The color is the median of a (2 * radius + 1) square, not one pixel: a single
    pixel can be noise or a reflection, and the median ignores such outliers.
    Limitation: the median of H is taken as a plain number, so for a color lying
    exactly on the 179/0 border (some reds) with noisy hue it can be off.
    """
    hsv = to_hsv(image, "Picking the marker color")
    height, width = hsv.shape[:2]
    if not (0 <= x < width and 0 <= y < height):
        raise InvalidParameterError(f"Point ({x}, {y}) is outside the image ({width} x {height}).")
    # Slices are cut at the image border, so a click near the edge still works.
    window = hsv[max(0, y - radius) : y + radius + 1, max(0, x - radius) : x + radius + 1]
    h, s, v = (int(value) for value in np.median(window.reshape(-1, 3), axis=0))

    hue_count = HUE_MAX + 1  # 180 values: 0-179
    return HsvRange(
        # Modulo: hue is circular, so 0 - 10 becomes 170 (h_min > h_max = wrapped).
        h_min=(h - tolerance.h) % hue_count,
        h_max=(h + tolerance.h) % hue_count,
        # S and V are not circular: they are cut at the ends of 0-255.
        s_min=max(0, s - tolerance.s),
        s_max=min(UINT8_MAX, s + tolerance.s),
        v_min=max(0, v - tolerance.v),
        v_max=min(UINT8_MAX, v + tolerance.v),
    )


def segment_marker(image: np.ndarray, hsv_range: HsvRange) -> np.ndarray:
    """Binary mask (uint8): 255 where the pixel color is inside the range, else 0."""
    hsv = to_hsv(image, "Marker segmentation")

    def in_hue_range(h_min: int, h_max: int) -> np.ndarray:
        lower = (h_min, hsv_range.s_min, hsv_range.v_min)
        upper = (h_max, hsv_range.s_max, hsv_range.v_max)
        return cv2.inRange(hsv, lower, upper)

    if hsv_range.h_min <= hsv_range.h_max:
        mask = in_hue_range(hsv_range.h_min, hsv_range.h_max)
    else:
        # The range passes through 0: two pieces, joined with OR.
        mask = cv2.bitwise_or(
            in_hue_range(hsv_range.h_min, HUE_MAX), in_hue_range(0, hsv_range.h_max)
        )

    # Opening = erosion then dilation: small blobs disappear in the erosion and
    # do not come back; larger ones are restored to (almost) their original shape.
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (OPENING_KERNEL_SIZE, OPENING_KERNEL_SIZE))
    return cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)


def find_marker(mask: np.ndarray, min_area: float) -> MarkerDetection | None:
    """Center of the largest blob of the mask; None when no blob has min_area pixels."""
    # RETR_EXTERNAL: only outer outlines (a hole inside the marker is not a
    # separate object); CHAIN_APPROX_SIMPLE: fewer points, the same shape.
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    largest = max(contours, key=cv2.contourArea)
    # Moments: m00 is the area, m10 / m00 and m01 / m00 are the mean x and y of
    # the blob, i.e. its center of mass.
    moments = cv2.moments(largest)
    area = moments["m00"]
    if area == 0 or area < min_area:
        return None
    return MarkerDetection(x=moments["m10"] / area, y=moments["m01"] / area, area=area)
