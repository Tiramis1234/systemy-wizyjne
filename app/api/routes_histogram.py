"""Histograms and statistics of the input and the result, for comparing them."""

import numpy as np
from fastapi import APIRouter
from pydantic import BaseModel

from app.api.dependencies import WorkspaceDep
from app.core.histogram import INTENSITY_BINS, common_scale, intensity_histograms
from app.core.image_stats import BrightnessStats, brightness_stats

router = APIRouter(prefix="/api/histograms", tags=["histograms"])


class ImageHistograms(BaseModel):
    histograms: dict[str, list[float]]  # percent of pixels per value: "gray", "b", "g", "r"
    stats: BrightnessStats


class HistogramComparison(BaseModel):
    input: ImageHistograms
    result: ImageHistograms
    bins: int
    y_max: float  # one vertical scale for all charts, in percent of pixels


def describe(image: np.ndarray) -> ImageHistograms:
    return ImageHistograms(histograms=intensity_histograms(image), stats=brightness_stats(image))


@router.get("")
def get_histograms(workspace: WorkspaceDep) -> HistogramComparison:
    input_side = describe(workspace.require_input())
    result_side = describe(workspace.require_result())
    return HistogramComparison(
        input=input_side,
        result=result_side,
        bins=INTENSITY_BINS,
        y_max=common_scale(input_side.histograms, result_side.histograms),
    )
