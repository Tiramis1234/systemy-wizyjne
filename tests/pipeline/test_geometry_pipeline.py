import numpy as np
import pytest
from pydantic import ValidationError

from app.core.geometry import CanvasMode, FlipMode, QuarterTurn
from app.pipeline.geometry_pipeline import GeometryParams, RotationParams, hex_to_bgr, run_pipeline


def make_image() -> np.ndarray:
    """4 x 6 color image with a white marker in the top-left corner."""
    image = np.zeros((4, 6, 3), dtype=np.uint8)
    image[0, 0] = 255
    return image


def test_default_params_return_copy_of_base() -> None:
    base = make_image()

    result = run_pipeline(base, GeometryParams())

    np.testing.assert_array_equal(result.image, base)
    assert result.image is not base
    assert result.steps == []


def test_flip_runs_before_quarter_turn() -> None:
    params = GeometryParams(flip=FlipMode.HORIZONTAL, quarter_turn=QuarterTurn.CW_90)

    result = run_pipeline(make_image(), params)

    # Flip moves the marker to (0, 5); a clockwise turn of a 4x6 image then
    # moves (row 0, col 5) to (row 5, col 3).
    assert result.image.shape[:2] == (6, 4)
    assert result.image[5, 3, 0] == 255
    assert [step.name for step in result.steps] == ["flip", "quarter turn"]


def test_steps_report_output_size() -> None:
    params = GeometryParams(quarter_turn=QuarterTurn.CW_90)

    result = run_pipeline(make_image(), params)

    assert result.steps[0].width == 4
    assert result.steps[0].height == 6


def test_grayscale_is_last_step() -> None:
    params = GeometryParams(flip=FlipMode.VERTICAL, grayscale=True)

    result = run_pipeline(make_image(), params)

    assert result.image.ndim == 2
    assert [step.name for step in result.steps] == ["flip", "grayscale"]


def test_running_twice_gives_the_same_result() -> None:
    # The result is always computed from the base, so it never stacks up.
    base = make_image()
    params = GeometryParams(quarter_turn=QuarterTurn.CW_90)

    first = run_pipeline(base, params)
    second = run_pipeline(base, params)

    np.testing.assert_array_equal(first.image, second.image)


def test_run_pipeline_does_not_modify_base() -> None:
    base = make_image()

    run_pipeline(base, GeometryParams(flip=FlipMode.BOTH, quarter_turn=QuarterTurn.CW_180))

    np.testing.assert_array_equal(base, make_image())


def test_rotation_step_uses_background_color() -> None:
    params = GeometryParams(
        rotation=RotationParams(angle=45, canvas=CanvasMode.EXPANDED), background="#ff0000"
    )

    result = run_pipeline(np.full((20, 20, 3), 255, dtype=np.uint8), params)

    assert result.steps[0].name == "rotation"
    assert (result.steps[0].width, result.steps[0].height) == (29, 29)
    assert tuple(result.image[0, 0]) == (0, 0, 255)  # red in BGR


def test_hex_to_bgr_reverses_channel_order() -> None:
    assert hex_to_bgr("#102030") == (0x30, 0x20, 0x10)


@pytest.mark.parametrize("color", ["red", "#12345", "#gggggg"])
def test_invalid_background_is_rejected(color: str) -> None:
    with pytest.raises(ValidationError):
        GeometryParams(background=color)


def test_angle_outside_range_is_rejected() -> None:
    with pytest.raises(ValidationError):
        RotationParams(angle=361)
