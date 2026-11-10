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
from app.core.errors import UnsupportedImageError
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


@dataclass(frozen=True)
class MarkerDetection:
    x: float  # center, in pixels of the image
    y: float
    area: float  # in pixels


def segment_marker(image: np.ndarray, hsv_range: HsvRange) -> np.ndarray:
    """Binary mask (uint8): 255 where the pixel color is inside the range, else 0."""
    require_uint8(image, "Marker segmentation")
    if is_gray(image):
        raise UnsupportedImageError(
            "Marker segmentation needs a color image (a gray one has no hue)."
        )
    hsv = cv2.cvtColor(image[:, :, :3], cv2.COLOR_BGR2HSV)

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
