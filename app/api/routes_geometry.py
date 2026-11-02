"""Comparing interpolation methods on the base image."""

from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.api.dependencies import WorkspaceDep
from app.api.routes_workspace import PREVIEW_FORMAT, png_response
from app.core.geometry import Interpolation
from app.core.image_io import encode_image
from app.pipeline.image_pipeline import scale_within_limits

router = APIRouter(prefix="/api/geometry", tags=["geometry"])


@router.get("/interpolation/{interpolation}")
def compare_interpolation(
    interpolation: Interpolation,
    width: Annotated[int, Query(gt=0)],
    height: Annotated[int, Query(gt=0)],
    workspace: WorkspaceDep,
) -> Response:
    """The base image scaled to width x height with one interpolation method.

    Always from the base image, not the result, so all three methods get the
    same input and the same target size and only the method differs.
    """
    scaled = scale_within_limits(workspace.require_input(), width, height, interpolation)
    return png_response(encode_image(scaled, PREVIEW_FORMAT))
