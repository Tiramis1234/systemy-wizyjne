"""Running the image pipeline: applying parameters to the input."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.dependencies import WorkspaceDep
from app.core.image_info import ImageInfo, describe_image
from app.pipeline.image_pipeline import PipelineParams, Step

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])


class PipelineResponse(BaseModel):
    result: ImageInfo
    steps: list[Step]


@router.post("/apply")
def apply_pipeline(params: PipelineParams, workspace: WorkspaceDep) -> PipelineResponse:
    steps = workspace.apply_pipeline(params)
    return PipelineResponse(result=describe_image(workspace.require_result()), steps=steps)


@router.get("/params")
def get_params(workspace: WorkspaceDep) -> PipelineParams:
    return workspace.params
