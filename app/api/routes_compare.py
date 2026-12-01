"""Comparing two inputs: brightness statistics and the pixel difference B - A."""

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.api.dependencies import WorkspaceDep
from app.api.routes_workspace import PREVIEW_FORMAT, png_response
from app.api.schemas import Comparison, PathRequest, SavedResponse
from app.core.image_io import encode_image, save_mask
from app.core.image_stats import BrightnessStats, brightness_stats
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


DifferenceView = Literal["amplified", "mask", "overlay"]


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
    image = {"amplified": result.amplified, "mask": result.mask, "overlay": result.overlay}[view]
    return png_response(encode_image(image, PREVIEW_FORMAT))


@router.post("/difference/mask/save")
def save_difference_mask(request: PathRequest, workspace: WorkspaceDep) -> SavedResponse:
    path = Path(request.path)
    save_mask(workspace.require_difference().mask, path)
    return SavedResponse(path=str(path))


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
