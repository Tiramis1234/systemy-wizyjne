"""Comparing two inputs: brightness statistics and the pixel difference B - A."""

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Response, UploadFile
from pydantic import BaseModel

from app.api.dependencies import WorkspaceDep
from app.api.routes_workspace import PREVIEW_FORMAT, png_response
from app.api.schemas import Comparison, PathRequest, SavedResponse
from app.core.difference import HistogramDifference, compare_histograms, probe
from app.core.histogram import channel_histogram, common_scale
from app.core.image_info import ImageInfo, describe_image
from app.core.image_io import check_extension, decode_image, encode_image, load_image, save_mask
from app.core.image_stats import BrightnessStats, brightness_stats
from app.core.operations import to_grayscale
from app.pipeline.difference import DifferenceParams

router = APIRouter(prefix="/api/compare", tags=["compare"])

Slot = Literal["A", "B"]


class MarkInfo(BaseModel):
    x: float
    y: float
    area: int
    sign: int  # +1: B brighter, -1: B darker


class DifferenceResponse(BaseModel):
    changed_percent: float
    marks: list[MarkInfo]
    steps: list[str]


DifferenceView = Literal["raw", "filtered", "mask", "overlay"]


class GrayHistograms(BaseModel):
    A: list[float]  # percent of pixels per gray level 0-255
    B: list[float]
    y_max: float  # one vertical scale for both charts
    stats_A: BrightnessStats
    stats_B: BrightnessStats
    difference: HistogramDifference


class ProbeResponse(BaseModel):
    x: int
    y: int
    a: list[list[int]]
    b: list[list[int]]
    difference: list[list[int]]


@router.get("/histograms")
def get_gray_histograms(workspace: WorkspaceDep) -> GrayHistograms:
    """Gray histograms of A and B on one scale, and how they differ."""
    a, b = workspace.require_snapshot("A"), workspace.require_snapshot("B")
    histograms = {"A": channel_histogram(to_grayscale(a)), "B": channel_histogram(to_grayscale(b))}
    return GrayHistograms(
        A=histograms["A"],
        B=histograms["B"],
        y_max=common_scale(histograms),
        stats_A=brightness_stats(a),
        stats_B=brightness_stats(b),
        difference=compare_histograms(a, b),
    )


@router.get("/probe")
def probe_point(workspace: WorkspaceDep, x: int, y: int, radius: int = 2) -> ProbeResponse:
    """Gray values of A, B and B - A around one point (default 5 x 5 square)."""
    found = probe(workspace.require_snapshot("A"), workspace.require_snapshot("B"), x, y, radius)
    return ProbeResponse(x=found.x, y=found.y, a=found.a, b=found.b, difference=found.difference)


@router.post("/difference")
def compute_difference(params: DifferenceParams, workspace: WorkspaceDep) -> DifferenceResponse:
    result = workspace.apply_difference(params)
    marks = [
        MarkInfo(x=mark.blob.x, y=mark.blob.y, area=mark.blob.area, sign=mark.sign)
        for mark in result.blobs
    ]
    return DifferenceResponse(
        changed_percent=result.changed_percent, marks=marks, steps=result.steps
    )


@router.get("/difference/defaults")
def get_difference_defaults() -> DifferenceParams:
    """Default parameters, so the frontend does not copy them.

    Declared before /difference/{view}, which would otherwise take "defaults" as a view.
    """
    return DifferenceParams()


@router.get("/difference/{view}")
def get_difference_image(view: DifferenceView, workspace: WorkspaceDep) -> Response:
    result = workspace.require_difference()
    images = {
        "raw": result.raw,
        "filtered": result.filtered,
        "mask": result.mask,
        "overlay": result.overlay,
    }
    image = images[view]
    return png_response(encode_image(image, PREVIEW_FORMAT))


@router.post("/difference/mask/save")
def save_difference_mask(request: PathRequest, workspace: WorkspaceDep) -> SavedResponse:
    path = Path(request.path)
    save_mask(workspace.require_difference().mask, path)
    return SavedResponse(path=str(path))


@router.post("/{slot}/load")
def load_slot(slot: Slot, request: PathRequest, workspace: WorkspaceDep) -> ImageInfo:
    """Load a file straight into A (reference) or B (sample)."""
    image = load_image(Path(request.path))
    workspace.set_snapshot(slot, image)
    return describe_image(image)


@router.post("/{slot}/upload")
def upload_slot(slot: Slot, file: UploadFile, workspace: WorkspaceDep) -> ImageInfo:
    check_extension(file.filename or "")
    image = decode_image(file.file.read())
    workspace.set_snapshot(slot, image)
    return describe_image(image)


@router.get("/{slot}/gray")
def get_snapshot_gray(slot: Slot, workspace: WorkspaceDep) -> Response:
    gray = to_grayscale(workspace.require_snapshot(slot))
    return png_response(encode_image(gray, PREVIEW_FORMAT))


@router.post("/{slot}")
def store_input(slot: Slot, workspace: WorkspaceDep) -> BrightnessStats:
    """Remember the current input as A or B and return its statistics."""
    return brightness_stats(workspace.store_snapshot(slot))


@router.get("/{slot}/image")
def get_snapshot(slot: Slot, workspace: WorkspaceDep) -> Response:
    return png_response(encode_image(workspace.require_snapshot(slot), PREVIEW_FORMAT))


@router.get("")
def compare(workspace: WorkspaceDep) -> Comparison:
    stats = {name: brightness_stats(image) for name, image in workspace.snapshots.items()}
    a, b = stats.get("A"), stats.get("B")
    difference = b.mean - a.mean if a and b else None
    return Comparison(A=a, B=b, mean_difference=difference)
