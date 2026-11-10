"""Marker tracking: parameters, color picking, start/stop of the loop, status, preview."""

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Request, Response

from app import settings
from app.api.dependencies import SourcesDep, TrackerDep
from app.api.routes_workspace import PREVIEW_FORMAT, png_response
from app.api.schemas import (
    CellInfo,
    PathRequest,
    PickRequest,
    PositionInfo,
    SavedResponse,
    TrackingStartRequest,
    TrackingStatus,
)
from app.config.params_io import load_model, save_model
from app.core.image_io import encode_image
from app.outputs.udp_position_sender import UdpPositionSender
from app.pipeline.marker_tracking import MarkerParams, describe_direction, pick_marker_color
from app.sources.camera_source import CameraSource
from app.tracking.tracker import MarkerTracker

router = APIRouter(prefix="/api/tracking", tags=["tracking"])

NO_RESULT_EXPLANATION = "No frame has been processed yet."


def build_status(tracker: MarkerTracker, port: int | None) -> TrackingStatus:
    result, message, packets_sent = tracker.snapshot()
    status = TrackingStatus(
        running=tracker.running,
        port=port,
        packets_sent=packets_sent,
        message=message,
        cell=None,
        position=None,
        command=None,
        explanation=NO_RESULT_EXPLANATION if result is None else result.explanation,
    )
    if result is not None and result.position is not None:
        status.cell = CellInfo(col=result.cell.col, row=result.cell.row)
        status.position = PositionInfo(u=result.position[0], v=result.position[1])
        status.command = describe_direction(result.direction)
    return status


@router.get("/params")
def get_params(tracker: TrackerDep) -> MarkerParams:
    return tracker.params


@router.put("/params")
def set_params(params: MarkerParams, tracker: TrackerDep) -> MarkerParams:
    tracker.params = params
    return tracker.params


@router.post("/pick")
def pick_color(request: PickRequest, sources: SourcesDep, tracker: TrackerDep) -> MarkerParams:
    """Set the HSV range from the color at the clicked point of the current frame."""
    frame = sources.require(CameraSource).read()
    tracker.params = pick_marker_color(frame, request.x, request.y, tracker.params)
    return tracker.params


@router.post("/start")
def start_tracking(
    body: TrackingStartRequest, request: Request, sources: SourcesDep, tracker: TrackerDep
) -> TrackingStatus:
    camera = sources.require(CameraSource)
    tracker.start(camera, UdpPositionSender(settings.GAME_HOST, body.port))
    # Remembered only to show in the status where the packets go.
    request.app.state.tracking_port = body.port
    return build_status(tracker, body.port)


@router.post("/stop")
def stop_tracking(request: Request, tracker: TrackerDep) -> TrackingStatus:
    tracker.stop()
    return build_status(tracker, request.app.state.tracking_port)


@router.get("/status")
def get_status(request: Request, tracker: TrackerDep) -> TrackingStatus:
    return build_status(tracker, request.app.state.tracking_port)


@router.get("/frame")
def get_frame(
    sources: SourcesDep, tracker: TrackerDep, view: Literal["overlay", "mask"] = "overlay"
) -> Response:
    """The latest processed frame; when the loop is not running, one is processed now."""
    result, _, _ = tracker.snapshot()
    if not tracker.running or result is None:
        result = tracker.preview(sources.require(CameraSource))
    image = result.overlay if view == "overlay" else result.mask
    return png_response(encode_image(image, PREVIEW_FORMAT))


@router.post("/config/save")
def save_config(request: PathRequest, tracker: TrackerDep) -> SavedResponse:
    path = Path(request.path)
    save_model(tracker.params, path)
    return SavedResponse(path=str(path))


@router.post("/config/load")
def load_config(request: PathRequest, tracker: TrackerDep) -> MarkerParams:
    """Read and validate a file, then use its parameters (a bad file changes nothing)."""
    tracker.params = load_model(MarkerParams, Path(request.path))
    return tracker.params
