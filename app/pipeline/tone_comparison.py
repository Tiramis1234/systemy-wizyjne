"""Measuring pipeline results for the P03 comparison of tonal corrections."""

from dataclasses import dataclass

import numpy as np

from app.core.histogram import channel_histogram
from app.core.image_stats import brightness_stats
from app.core.operations import to_grayscale
from app.pipeline.image_pipeline import PipelineParams, run_pipeline


@dataclass(frozen=True)
class Measurement:
    mean: float
    black_percent: float
    white_percent: float
    minimum: int
    peak: int  # the most frequent gray value: the top of the histogram
    maximum: int


def measure(base: np.ndarray, params: PipelineParams) -> Measurement:
    """Values of the result, computed on its grayscale version."""
    result = run_pipeline(base, params).image
    stats = brightness_stats(result)
    peak = int(np.argmax(channel_histogram(to_grayscale(result))))
    return Measurement(
        stats.mean, stats.black_percent, stats.white_percent, stats.min, peak, stats.max
    )
