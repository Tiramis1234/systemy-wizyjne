"""Measuring pipeline results for the P03 comparison of tonal corrections."""

from dataclasses import dataclass

import numpy as np

from app.core.image_stats import brightness_stats
from app.pipeline.image_pipeline import PipelineParams, run_pipeline


@dataclass(frozen=True)
class Measurement:
    mean: float
    black_percent: float
    white_percent: float


def measure(base: np.ndarray, params: PipelineParams) -> Measurement:
    """Values of the result, computed on its grayscale version."""
    stats = brightness_stats(run_pipeline(base, params).image)
    return Measurement(stats.mean, stats.black_percent, stats.white_percent)
