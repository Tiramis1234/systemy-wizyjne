"""Geometry pipeline: all transformation parameters and the fixed order of steps.

The result is always computed from the base image (the loaded image or the
chosen video frame) with the full set of parameters, so changing a parameter
never processes an already processed result again.

Order of steps:
  flip -> quarter turn -> rotation -> grayscale
Grayscale is last, so every geometric step works on the original colors.
"""

from dataclasses import dataclass

import numpy as np
from pydantic import BaseModel, Field

from app.core.geometry import (
    BGR,
    CanvasMode,
    FlipMode,
    QuarterTurn,
    flip,
    rotate,
    rotate_quarter,
)
from app.core.operations import to_grayscale


class RotationParams(BaseModel):
    # Degrees, clockwise. One full turn each way covers every orientation.
    angle: float = Field(default=0, ge=-360, le=360)
    # Same size by default, so a small correction does not change the image size.
    canvas: CanvasMode = CanvasMode.SAME


class GeometryParams(BaseModel):
    """All pipeline parameters. The defaults change nothing (result = base)."""

    flip: FlipMode = FlipMode.NONE
    quarter_turn: QuarterTurn = QuarterTurn.NONE
    rotation: RotationParams = RotationParams()
    # Fills areas not covered by the image (rotation). "#rrggbb", like the
    # browser's color picker; black by default, the usual neutral background.
    background: str = Field(default="#000000", pattern=r"^#[0-9a-fA-F]{6}$")
    grayscale: bool = False


class Step(BaseModel):
    """One applied step and the size of its output, shown to the user."""

    name: str
    width: int
    height: int


@dataclass
class PipelineResult:
    image: np.ndarray
    steps: list[Step]


def hex_to_bgr(color: str) -> BGR:
    """ "#rrggbb" -> (b, g, r): the browser gives RGB, OpenCV works in BGR."""
    red, green, blue = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return blue, green, red


def make_step(name: str, image: np.ndarray) -> Step:
    height, width = image.shape[:2]
    return Step(name=name, width=width, height=height)


def run_pipeline(base: np.ndarray, params: GeometryParams) -> PipelineResult:
    image = base.copy()
    steps: list[Step] = []

    if params.flip != FlipMode.NONE:
        image = flip(image, params.flip)
        steps.append(make_step("flip", image))

    if params.quarter_turn != QuarterTurn.NONE:
        image = rotate_quarter(image, params.quarter_turn)
        steps.append(make_step("quarter turn", image))

    if params.rotation.angle != 0:
        image = rotate(
            image, params.rotation.angle, params.rotation.canvas, hex_to_bgr(params.background)
        )
        steps.append(make_step("rotation", image))

    if params.grayscale:
        image = to_grayscale(image)
        steps.append(make_step("grayscale", image))

    return PipelineResult(image=image, steps=steps)
