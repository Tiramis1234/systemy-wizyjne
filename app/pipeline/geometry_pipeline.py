"""Geometry pipeline: all transformation parameters and the fixed order of steps.

The result is always computed from the base image (the loaded image or the
chosen video frame) with the full set of parameters, so changing a parameter
never processes an already processed result again.

Order of steps:
  flip -> quarter turn -> grayscale
Grayscale is last, so every geometric step works on the original colors.
"""

from dataclasses import dataclass

import numpy as np
from pydantic import BaseModel

from app.core.geometry import FlipMode, QuarterTurn, flip, rotate_quarter
from app.core.operations import to_grayscale


class GeometryParams(BaseModel):
    """All pipeline parameters. The defaults change nothing (result = base)."""

    flip: FlipMode = FlipMode.NONE
    quarter_turn: QuarterTurn = QuarterTurn.NONE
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

    if params.grayscale:
        image = to_grayscale(image)
        steps.append(make_step("grayscale", image))

    return PipelineResult(image=image, steps=steps)
