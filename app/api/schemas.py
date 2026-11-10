"""Request bodies of the HTTP API."""

from pydantic import BaseModel, Field

from app import settings
from app.core.image_stats import BrightnessStats
from app.core.operations import Operation


class PathRequest(BaseModel):
    path: str


class ApplyRequest(BaseModel):
    operation: Operation


class SavedResponse(BaseModel):
    path: str


class FrameRequest(BaseModel):
    index: int


class VideoInfo(BaseModel):
    frame_count: int
    fps: float
    width: int
    height: int


class CameraRequest(BaseModel):
    index: int = settings.CAMERA_INDEX


class CameraInfo(BaseModel):
    width: int
    height: int


class Comparison(BaseModel):
    A: BrightnessStats | None
    B: BrightnessStats | None
    mean_difference: float | None  # B.mean - A.mean; positive = B is brighter


class PickRequest(BaseModel):
    """A clicked point of the tracking preview, in pixels of the frame."""

    x: int
    y: int


class TrackingStartRequest(BaseModel):
    # 1-65535 is the range of valid UDP ports (the same check the game does).
    port: int = Field(default=settings.GAME_PORT, ge=1, le=65535)


class CellInfo(BaseModel):
    col: int
    row: int


class PositionInfo(BaseModel):
    u: float
    v: float


class TrackingStatus(BaseModel):
    running: bool
    port: int | None  # where packets go; None when tracking never started
    packets_sent: int
    message: str  # state of the loop, e.g. why it stopped
    cell: CellInfo | None
    position: PositionInfo | None  # None = marker not visible
    command: str | None  # what the game does with this position, e.g. "left + down"
    explanation: str
