"""Image pipeline: all processing parameters and the fixed order of steps.

The result is always computed from the base image (the loaded image or the
chosen video frame) with the full set of parameters, so changing a parameter
never processes an already processed result again.

Order of steps:
  crop to ROI -> flip -> quarter turn -> rotation -> scale -> translation -> grayscale
  -> tone correction -> histogram equalization
The size of every step that can grow the image is computed and checked
against the limits in app/settings.py before the step runs.
The ROI is first, because it is drawn on the base image, so its coordinates
are valid only before any transformation. Grayscale follows the geometry, so
every geometric step works on the original colors. Tone comes after grayscale,
so with grayscale on it corrects exactly the image that is shown. Equalization
is last, because it adapts to the histogram that the earlier steps produced.
"""

from dataclasses import dataclass
from enum import StrEnum

import numpy as np
from pydantic import BaseModel, Field

from app import settings
from app.core.equalization import equalize_clahe, equalize_global
from app.core.geometry import (
    BGR,
    CanvasMode,
    FlipMode,
    Interpolation,
    QuarterTurn,
    ScaleMode,
    check_output_size,
    crop,
    flip,
    rotate,
    rotate_quarter,
    rotated_size,
    scale,
    scaled_size,
    translate,
)
from app.core.image_types import is_gray
from app.core.operations import to_grayscale
from app.core.tone import adjust_tone


class Roi(BaseModel):
    """Rectangle in base image pixels: top-left corner, width and height.

    No range checks here: crop() checks the ROI against the actual image and
    explains what is wrong (empty, outside the image).
    """

    x: int
    y: int
    width: int
    height: int


class RotationParams(BaseModel):
    # Degrees, clockwise. One full turn each way covers every orientation.
    angle: float = Field(default=0, ge=-360, le=360)
    # Same size by default, so a small correction does not change the image size.
    canvas: CanvasMode = CanvasMode.SAME


class ScaleParams(BaseModel):
    mode: ScaleMode = ScaleMode.FACTOR
    # 1.0 = no change. Must be > 0: 0 gives an empty image, negative has no meaning.
    factor: float = Field(default=1.0, gt=0)
    # Used only in "size" mode; no default, because it depends on the image.
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)
    # LINEAR: OpenCV's default for resize, a good general-purpose compromise.
    interpolation: Interpolation = Interpolation.LINEAR

    def is_identity(self) -> bool:
        return self.mode == ScaleMode.FACTOR and self.factor == 1


class TranslationParams(BaseModel):
    # Pixels; positive dx = right, positive dy = down (image coordinates).
    # A shift larger than the biggest allowed image only gives the background.
    dx: int = Field(default=0, ge=-settings.MAX_OUTPUT_SIDE, le=settings.MAX_OUTPUT_SIDE)
    dy: int = Field(default=0, ge=-settings.MAX_OUTPUT_SIDE, le=settings.MAX_OUTPUT_SIDE)


class ToneParams(BaseModel):
    # O = contrast * 255 * (I / 255) ** gamma + brightness; defaults change nothing.
    # Above 0: 0 gives a constant image, a negative power reverses the curve.
    # At 5 nearly all mid-tones are already dark, so more gives nothing useful.
    gamma: float = Field(default=1.0, gt=0, le=5)
    # Not negative, as that would invert the image. At 3 values over 85 reach 255.
    contrast: float = Field(default=1.0, ge=0, le=3)
    # The full uint8 range each way: more cannot change the image further.
    brightness: int = Field(default=0, ge=-255, le=255)

    def is_identity(self) -> bool:
        return self.gamma == 1 and self.contrast == 1 and self.brightness == 0


class EqualizationMethod(StrEnum):
    NONE = "none"
    GLOBAL = "global"
    CLAHE = "clahe"


class EqualizationParams(BaseModel):
    method: EqualizationMethod = EqualizationMethod.NONE
    # Used only by CLAHE. 2.0: value from the OpenCV CLAHE tutorial, a moderate gain.
    # Above 0, because OpenCV treats 0 as "no limit", which amplifies noise without
    # bound. 40: createCLAHE's own default, a very weak limit.
    clip_limit: float = Field(default=2.0, gt=0, le=40)
    # 8 x 8: createCLAHE's default. At least one tile. At 32 a tile of a 640 x 420
    # image is 20 x 13 px, too small to hold a meaningful histogram.
    tile_width: int = Field(default=8, ge=1, le=32)
    tile_height: int = Field(default=8, ge=1, le=32)


class PipelineParams(BaseModel):
    """All pipeline parameters. The defaults change nothing (result = base)."""

    roi: Roi | None = None  # None = whole image
    flip: FlipMode = FlipMode.NONE
    quarter_turn: QuarterTurn = QuarterTurn.NONE
    rotation: RotationParams = RotationParams()
    scale: ScaleParams = ScaleParams()
    translation: TranslationParams = TranslationParams()
    # Fills areas not covered by the image (rotation, translation).
    # "#rrggbb", like the browser's color picker; black by default, the usual
    # neutral background.
    background: str = Field(default="#000000", pattern=r"^#[0-9a-fA-F]{6}$")
    grayscale: bool = False
    tone: ToneParams = ToneParams()
    equalization: EqualizationParams = EqualizationParams()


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


def check_limits(width: int, height: int) -> None:
    check_output_size(width, height, settings.MAX_OUTPUT_SIDE, settings.MAX_OUTPUT_PIXELS)


def scale_within_limits(
    image: np.ndarray, width: int, height: int, interpolation: Interpolation
) -> np.ndarray:
    """Scale to width x height, refusing a size over the limits before scaling."""
    check_limits(width, height)
    return scale(image, width, height, interpolation)


def make_step(name: str, image: np.ndarray) -> Step:
    height, width = image.shape[:2]
    return Step(name=name, width=width, height=height)


def run_equalization(image: np.ndarray, params: EqualizationParams) -> tuple[np.ndarray, str]:
    """The equalized image and a step name that says what was processed."""
    target = "grayscale image" if is_gray(image) else "Lab, channel L"
    if params.method == EqualizationMethod.GLOBAL:
        return equalize_global(image), f"equalizeHist ({target})"
    equalized = equalize_clahe(image, params.clip_limit, params.tile_width, params.tile_height)
    grid = f"{params.tile_width} x {params.tile_height}"
    return equalized, f"CLAHE (clipLimit {params.clip_limit:g}, grid {grid}, {target})"


def run_pipeline(base: np.ndarray, params: PipelineParams) -> PipelineResult:
    image = base.copy()
    steps: list[Step] = []

    if params.roi is not None:
        roi = params.roi
        image = crop(image, roi.x, roi.y, roi.width, roi.height)
        steps.append(make_step("crop to ROI", image))

    if params.flip != FlipMode.NONE:
        image = flip(image, params.flip)
        steps.append(make_step("flip", image))

    if params.quarter_turn != QuarterTurn.NONE:
        image = rotate_quarter(image, params.quarter_turn)
        steps.append(make_step("quarter turn", image))

    if params.rotation.angle != 0:
        height, width = image.shape[:2]
        check_limits(*rotated_size(width, height, params.rotation.angle, params.rotation.canvas))
        image = rotate(
            image, params.rotation.angle, params.rotation.canvas, hex_to_bgr(params.background)
        )
        steps.append(make_step("rotation", image))

    if not params.scale.is_identity():
        height, width = image.shape[:2]
        new_width, new_height = scaled_size(
            width,
            height,
            params.scale.mode,
            params.scale.factor,
            params.scale.width,
            params.scale.height,
        )
        image = scale_within_limits(image, new_width, new_height, params.scale.interpolation)
        steps.append(make_step("scale", image))

    if params.translation.dx != 0 or params.translation.dy != 0:
        image = translate(
            image, params.translation.dx, params.translation.dy, hex_to_bgr(params.background)
        )
        steps.append(make_step("translation", image))

    if params.grayscale:
        image = to_grayscale(image)
        steps.append(make_step("grayscale", image))

    if not params.tone.is_identity():
        tone = params.tone
        image = adjust_tone(image, tone.gamma, tone.contrast, tone.brightness)
        name = (
            f"tone correction (gamma {tone.gamma:g}, contrast {tone.contrast:g}, "
            f"brightness {tone.brightness})"
        )
        steps.append(make_step(name, image))

    if params.equalization.method != EqualizationMethod.NONE:
        image, name = run_equalization(image, params.equalization)
        steps.append(make_step(name, image))

    return PipelineResult(image=image, steps=steps)
