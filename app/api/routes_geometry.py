"""Geometry pipeline: applying parameters to the input and reading them back."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.dependencies import WorkspaceDep
from app.core.image_info import ImageInfo, describe_image
from app.pipeline.geometry_pipeline import GeometryParams, Step

router = APIRouter(prefix="/api/geometry", tags=["geometry"])


class GeometryResponse(BaseModel):
    result: ImageInfo
    steps: list[Step]


@router.post("/apply")
def apply_geometry(params: GeometryParams, workspace: WorkspaceDep) -> GeometryResponse:
    steps = workspace.apply_pipeline(params)
    return GeometryResponse(result=describe_image(workspace.require_result()), steps=steps)


@router.get("/params")
def get_params(workspace: WorkspaceDep) -> GeometryParams:
    return workspace.params
