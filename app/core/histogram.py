"""Intensity histograms used to compare an image before and after a correction."""

import cv2
import numpy as np

from app.core.channels import Channel, available_channels, channel_data
from app.core.image_types import require_uint8

# One bin per possible value of 8-bit data, so no two levels are merged.
INTENSITY_BINS = 256
# calcHist's upper range limit is exclusive, so 256 is needed for the value 255 to count.
INTENSITY_RANGE = [0, 256]
HISTOGRAM_CHANNELS = (Channel.GRAY, Channel.B, Channel.G, Channel.R)


def channel_histogram(data: np.ndarray) -> list[float]:
    """Percent of pixels per intensity value.

    Percent instead of a pixel count: geometry steps can change the number of
    pixels, and percent stays comparable between the input and the result.
    """
    counts = cv2.calcHist([data], [0], None, [INTENSITY_BINS], INTENSITY_RANGE).flatten()
    return (counts.astype(np.float64) * 100 / data.size).tolist()


def intensity_histograms(image: np.ndarray) -> dict[str, list[float]]:
    """Histograms of gray and, for a color image, of B, G and R."""
    require_uint8(image, "Histogram")
    channels = available_channels(image)
    return {
        channel.value: channel_histogram(channel_data(image, channel))
        for channel in HISTOGRAM_CHANNELS
        if channel in channels
    }


def common_scale(*histogram_sets: dict[str, list[float]]) -> float:
    """The highest bar of all histograms, so that compared charts share one vertical axis."""
    return max(max(values) for histograms in histogram_sets for values in histograms.values())
