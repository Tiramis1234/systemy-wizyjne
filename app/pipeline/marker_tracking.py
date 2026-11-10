"""Marker tracking: one camera frame -> the position that is sent to the game.

Order of steps:
  mirror -> HSV mask -> largest blob -> grid cell -> (u, v) = center of the cell

The mirror is first, so everything after it (the mask, the overlay, the clicked
point when picking a color) uses the same coordinates as the preview on screen.
"""

from dataclasses import dataclass

import numpy as np
from pydantic import BaseModel, Field

from app.core.geometry import FlipMode, flip
from app.core.marker import (
    GridCell,
    HsvRange,
    HsvTolerance,
    MarkerDetection,
    cell_center,
    draw_overlay,
    find_marker,
    range_from_sample,
    segment_marker,
    to_grid_cell,
)

# How the game turns a coordinate into a command (read from the game program):
# below 0.25 -> -1 (left / up), above 0.75 -> +1 (right / down), between -> 0.
GAME_LOW_THRESHOLD = 0.25
GAME_HIGH_THRESHOLD = 0.75

X_NAMES = {-1: "left", 1: "right"}
Y_NAMES = {-1: "up", 1: "down"}


class MarkerParams(BaseModel):
    hsv_range: HsvRange = HsvRange()
    # Smallest blob accepted as the marker, in pixels. 300 px is a circle about
    # 20 px wide: about 3% of the width of a 640 x 480 frame. Smaller blobs of
    # the marker color are usually background details, not the marker.
    min_area: int = Field(default=300, ge=1)
    # 3 parts per axis = the 3 x 3 zones of the game: the centers of the cells
    # are 1/6, 1/2 and 5/6, i.e. below 0.25, between the thresholds and above
    # 0.75. One cell is exactly one command (e.g. top-left = left + up, middle
    # = STOP), and large cells are easy to hit and hold with the marker.
    # A finer grid (e.g. 8: thresholds 2/8 and 6/8 lie on its lines) works too.
    grid_size: int = Field(default=3, ge=1, le=64)
    # A camera facing the user shows them like a stranger, not like a mirror:
    # moving the hand right moves it left in the image. Flipping the frame makes
    # the marker (and the probe in the game) follow the hand.
    mirror: bool = True
    # Color picking: a 11 x 11 px square around the click (radius 5) is larger
    # than single-pixel noise and smaller than the marker.
    pick_radius: int = Field(default=5, ge=0, le=50)
    pick_tolerance: HsvTolerance = HsvTolerance()


@dataclass(frozen=True)
class TrackResult:
    marker: MarkerDetection | None
    cell: GridCell | None
    position: tuple[float, float] | None  # (u, v) sent to the game
    direction: tuple[int, int] | None  # (dx, dy) the game derives from the position
    explanation: str
    overlay: np.ndarray  # frame with grid, cell and marker center
    mask: np.ndarray  # binary mask of the marker color


def prepare_frame(frame: np.ndarray, params: MarkerParams) -> np.ndarray:
    """The frame as it is shown and processed: mirrored if requested."""
    return flip(frame, FlipMode.HORIZONTAL) if params.mirror else frame


def game_direction(position: tuple[float, float]) -> tuple[int, int]:
    """The command the game derives from (u, v): -1, 0 or +1 for each axis."""

    def axis(value: float) -> int:
        if value < GAME_LOW_THRESHOLD:
            return -1
        if value > GAME_HIGH_THRESHOLD:
            return 1
        return 0

    u, v = position
    return (axis(u), axis(v))


def describe_direction(direction: tuple[int, int]) -> str:
    dx, dy = direction
    names = [X_NAMES[dx]] if dx else []
    if dy:
        names.append(Y_NAMES[dy])
    return " + ".join(names) if names else "STOP"


def track_frame(frame: np.ndarray, params: MarkerParams) -> TrackResult:
    image = prepare_frame(frame, params)
    mask = segment_marker(image, params.hsv_range)
    marker = find_marker(mask, params.min_area)

    if marker is None:
        return TrackResult(
            marker=None,
            cell=None,
            position=None,
            direction=None,
            explanation=(
                f"Marker not visible: no blob of the chosen color with at least "
                f"{params.min_area} px. The game receives null coordinates."
            ),
            overlay=draw_overlay(image, None, None, params.grid_size),
            mask=mask,
        )

    height, width = image.shape[:2]
    cell = to_grid_cell(marker.x, marker.y, width, height, params.grid_size)
    position = cell_center(cell, params.grid_size)
    direction = game_direction(position)
    u, v = position
    explanation = (
        f"Marker at ({marker.x:.0f}, {marker.y:.0f}) px, area {marker.area:.0f} px. "
        f"Cell: column {cell.col}, row {cell.row} of {params.grid_size} x {params.grid_size}. "
        f"Sent: u = {u:.4f}, v = {v:.4f} (cell center). "
        f"Game command: {describe_direction(direction)}."
    )
    return TrackResult(
        marker=marker,
        cell=cell,
        position=position,
        direction=direction,
        explanation=explanation,
        overlay=draw_overlay(image, marker, cell, params.grid_size),
        mask=mask,
    )


def pick_marker_color(frame: np.ndarray, x: int, y: int, params: MarkerParams) -> MarkerParams:
    """New parameters whose HSV range matches the color at (x, y) of the preview."""
    image = prepare_frame(frame, params)
    hsv_range = range_from_sample(image, x, y, params.pick_radius, params.pick_tolerance)
    return params.model_copy(update={"hsv_range": hsv_range})
