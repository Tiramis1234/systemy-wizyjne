"""Color channels of the input or the result: descriptions and previews."""

from typing import Literal

import numpy as np
from fastapi import APIRouter, Response

from app.api.dependencies import WorkspaceDep
from app.api.routes_workspace import PREVIEW_FORMAT, png_response
from app.core.channels import Channel, ChannelInfo, channel_preview, describe_channels
from app.core.image_io import encode_image
from app.workspace import Workspace

router = APIRouter(prefix="/api/channels", tags=["channels"])

Source = Literal["input", "result"]


def source_image(source: Source, workspace: Workspace) -> np.ndarray:
    return workspace.require_input() if source == "input" else workspace.require_result()


@router.get("/{source}")
def get_descriptions(source: Source, workspace: WorkspaceDep) -> list[ChannelInfo]:
    return describe_channels(source_image(source, workspace))


@router.get("/{source}/{channel}")
def get_preview(source: Source, channel: Channel, workspace: WorkspaceDep) -> Response:
    preview = channel_preview(source_image(source, workspace), channel)
    return png_response(encode_image(preview, PREVIEW_FORMAT))
