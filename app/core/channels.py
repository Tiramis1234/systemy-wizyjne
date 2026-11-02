"""Color channels of an image: real data values and previews for display.

channel_data() returns what OpenCV really stores. channel_preview() returns what
is shown on the screen. They differ only for H, whose values end at 179, so on
its own it would look darker than the other channels.
"""

from dataclasses import dataclass
from enum import StrEnum

import cv2
import numpy as np

from app.core.errors import UnsupportedImageError
from app.core.image_checks import is_gray, require_uint8
from app.core.operations import to_grayscale

UINT8_MAX = 255
# uint8 cannot hold 360 degrees, so COLOR_BGR2HSV stores hue as degrees / 2.
HUE_MAX = 179


class Channel(StrEnum):
    GRAY = "gray"
    B = "b"
    G = "g"
    R = "r"
    H = "h"
    S = "s"
    V = "v"


@dataclass(frozen=True)
class ChannelSpec:
    label: str
    meaning: str
    range_max: int


CHANNEL_SPECS: dict[Channel, ChannelSpec] = {
    Channel.GRAY: ChannelSpec("Gray", "brightness: Y = 0.299 R + 0.587 G + 0.114 B", UINT8_MAX),
    Channel.B: ChannelSpec("B (blue)", "amount of blue light", UINT8_MAX),
    Channel.G: ChannelSpec("G (green)", "amount of green light", UINT8_MAX),
    Channel.R: ChannelSpec("R (red)", "amount of red light", UINT8_MAX),
    Channel.H: ChannelSpec(
        "H (hue)", "color type, degrees / 2, circular: 0 and 179 are both red", HUE_MAX
    ),
    Channel.S: ChannelSpec("S (saturation)", "color purity: 0 = gray, 255 = pure color", UINT8_MAX),
    Channel.V: ChannelSpec("V (value)", "brightness: max(B, G, R)", UINT8_MAX),
}

BGR_INDEX = {Channel.B: 0, Channel.G: 1, Channel.R: 2}
HSV_INDEX = {Channel.H: 0, Channel.S: 1, Channel.V: 2}


@dataclass(frozen=True)
class ChannelInfo:
    channel: Channel
    label: str
    meaning: str
    range_min: int  # range of the data, not of the preview
    range_max: int
    preview_note: str
    min: int  # values found in this image
    max: int
    mean: float


def channel_data(image: np.ndarray, channel: Channel) -> np.ndarray:
    """The real values of one channel, as a one-channel uint8 array."""
    require_uint8(image, "Channel preview")
    if channel == Channel.GRAY:
        return to_grayscale(image)
    if is_gray(image):
        raise UnsupportedImageError(
            f"This image has one channel, so it has no {channel.value.upper()} channel."
        )
    if channel in BGR_INDEX:
        return image[:, :, BGR_INDEX[channel]].copy()
    # [:, :, :3] drops an alpha channel: it holds transparency, not color.
    hsv = cv2.cvtColor(image[:, :, :3], cv2.COLOR_BGR2HSV)
    return hsv[:, :, HSV_INDEX[channel]]


def channel_preview(image: np.ndarray, channel: Channel) -> np.ndarray:
    """Values for display: full black-to-white range. Never use them as data."""
    data = channel_data(image, channel)
    if channel != Channel.H:
        return data
    return np.rint(data.astype(np.float32) * UINT8_MAX / HUE_MAX).astype(np.uint8)


def available_channels(image: np.ndarray) -> list[Channel]:
    return [Channel.GRAY] if is_gray(image) else list(Channel)


def describe_channels(image: np.ndarray) -> list[ChannelInfo]:
    return [describe_channel(image, channel) for channel in available_channels(image)]


def describe_channel(image: np.ndarray, channel: Channel) -> ChannelInfo:
    data = channel_data(image, channel)
    spec = CHANNEL_SPECS[channel]
    return ChannelInfo(
        channel=channel,
        label=spec.label,
        meaning=spec.meaning,
        range_min=0,
        range_max=spec.range_max,
        preview_note=(
            f"preview = data * {UINT8_MAX} / {HUE_MAX}"
            if channel == Channel.H
            else "preview = data"
        ),
        min=int(data.min()),
        max=int(data.max()),
        mean=float(data.mean()),
    )
