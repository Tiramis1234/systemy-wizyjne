"""Segmentation of the current result: masks, the masked image, saving, configs."""

from pathlib import Path

from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.api.dependencies import WorkspaceDep
from app.api.routes_workspace import PREVIEW_FORMAT, png_response
from app.api.schemas import PathRequest, SavedResponse
from app.config.params_io import load_model, save_model
from app.core.image_io import encode_image, save_mask
from app.pipeline.segmentation import SegmentationParams, SegmentationStep

router = APIRouter(prefix="/api/segmentation", tags=["segmentation"])


class SegmentationResponse(BaseModel):
    width: int
    height: int
    white_percent: float  # share of object pixels in the final mask
    otsu_thresholds: dict[str, int]
    steps: list[SegmentationStep]


@router.post("/apply")
def apply_segmentation(params: SegmentationParams, workspace: WorkspaceDep) -> SegmentationResponse:
    result = workspace.apply_segmentation(params)
    height, width = result.mask.shape[:2]
    return SegmentationResponse(
        width=width,
        height=height,
        white_percent=result.white_percent,
        otsu_thresholds=result.otsu_thresholds,
        steps=result.steps,
    )


@router.get("/params")
def get_params(workspace: WorkspaceDep) -> SegmentationParams:
    return workspace.segmentation_params


@router.get("/mask")
def get_mask(workspace: WorkspaceDep) -> Response:
    return png_response(encode_image(workspace.require_segmentation().mask, PREVIEW_FORMAT))


@router.get("/masked")
def get_masked(workspace: WorkspaceDep) -> Response:
    return png_response(encode_image(workspace.require_segmentation().masked, PREVIEW_FORMAT))


@router.post("/mask/save")
def save_mask_file(request: PathRequest, workspace: WorkspaceDep) -> SavedResponse:
    """Save the binary mask on the server (PNG only)."""
    path = Path(request.path)
    save_mask(workspace.require_segmentation().mask, path)
    return SavedResponse(path=str(path))


@router.get("/mask/download")
def download_mask(workspace: WorkspaceDep) -> Response:
    """Send the binary mask to the browser as a PNG file to save."""
    return Response(
        content=encode_image(workspace.require_segmentation().mask, ".png"),
        media_type="image/png",
        headers={"Content-Disposition": 'attachment; filename="mask.png"'},
    )


@router.post("/config/save")
def save_config(request: PathRequest, workspace: WorkspaceDep) -> SavedResponse:
    path = Path(request.path)
    save_model(workspace.segmentation_params, path)
    return SavedResponse(path=str(path))


@router.post("/config/load")
def load_config(request: PathRequest) -> SegmentationParams:
    """Read and validate a file; the frontend then applies the returned parameters."""
    return load_model(SegmentationParams, Path(request.path))
