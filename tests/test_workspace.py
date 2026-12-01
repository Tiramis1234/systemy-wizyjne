import numpy as np
import pytest

from app.core.errors import InvalidRoiError
from app.core.geometry import FlipMode, QuarterTurn
from app.core.operations import Operation
from app.pipeline.image_pipeline import PipelineParams, Roi
from app.pipeline.segmentation import SegmentationParams
from app.workspace import Workspace


def test_new_workspace_has_no_input() -> None:
    assert Workspace().input is None


def test_set_input_stores_a_copy() -> None:
    workspace = Workspace()
    image = np.zeros((2, 2, 3), dtype=np.uint8)

    workspace.set_input(image)
    image[0, 0] = 255  # changing the caller's array must not change the workspace

    assert workspace.input is not None
    assert workspace.input[0, 0, 0] == 0


def test_require_input_without_image_raises() -> None:
    with pytest.raises(LookupError):
        Workspace().require_input()


def make_color_image() -> np.ndarray:
    return np.full((4, 4, 3), 100, dtype=np.uint8)


def test_set_input_makes_result_equal_to_input() -> None:
    workspace = Workspace()

    workspace.set_input(make_color_image())

    np.testing.assert_array_equal(workspace.require_result(), make_color_image())


def test_apply_grayscale_changes_result_but_not_input() -> None:
    workspace = Workspace()
    workspace.set_input(make_color_image())

    workspace.apply(Operation.GRAYSCALE)

    assert workspace.require_result().ndim == 2
    assert workspace.require_input().ndim == 3


def test_reset_restores_result_to_input() -> None:
    workspace = Workspace()
    workspace.set_input(make_color_image())
    workspace.apply(Operation.GRAYSCALE)

    workspace.reset()

    np.testing.assert_array_equal(workspace.require_result(), make_color_image())


def test_apply_without_input_raises() -> None:
    with pytest.raises(LookupError):
        Workspace().apply(Operation.GRAYSCALE)


def test_apply_pipeline_computes_result_from_input() -> None:
    workspace = Workspace()
    workspace.set_input(np.zeros((4, 6, 3), dtype=np.uint8))
    params = PipelineParams(quarter_turn=QuarterTurn.CW_90)

    workspace.apply_pipeline(params)
    workspace.apply_pipeline(params)  # applied twice: still one turn, not two

    assert workspace.require_result().shape == (6, 4, 3)
    assert workspace.params == params


def test_reset_restores_default_params() -> None:
    workspace = Workspace()
    workspace.set_input(make_color_image())
    workspace.apply_pipeline(PipelineParams(flip=FlipMode.BOTH))

    workspace.reset()

    assert workspace.params == PipelineParams()


def test_new_input_restores_default_params() -> None:
    workspace = Workspace()
    workspace.set_input(make_color_image())
    workspace.apply_pipeline(PipelineParams(flip=FlipMode.BOTH))

    workspace.set_input(make_color_image())

    assert workspace.params == PipelineParams()


def test_segmentation_runs_on_the_result_and_is_cleared_by_a_new_result() -> None:
    workspace = Workspace()
    image = np.full((10, 20, 3), 200, dtype=np.uint8)
    image[2:8, 2:8] = 30  # dark square
    workspace.set_input(image)
    workspace.apply_pipeline(PipelineParams(flip=FlipMode.HORIZONTAL))

    result = workspace.apply_segmentation(SegmentationParams())

    # The square was flipped to the right side, so segmentation saw the result.
    assert result.mask[5, 15] == 255
    assert result.mask[5, 5] == 0
    assert workspace.segmentation_params == SegmentationParams()

    workspace.apply_pipeline(PipelineParams())
    with pytest.raises(LookupError):
        workspace.require_segmentation()


def test_segmentation_failure_keeps_the_previous_mask() -> None:
    workspace = Workspace()
    workspace.set_input(np.full((10, 20, 3), 200, dtype=np.uint8))
    first = workspace.apply_segmentation(SegmentationParams())

    with pytest.raises(InvalidRoiError):
        workspace.apply_segmentation(SegmentationParams(roi=Roi(x=50, y=0, width=5, height=5)))

    assert workspace.require_segmentation() is first
