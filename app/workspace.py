"""In-memory state of the application: input, result, mask and comparison snapshots.

The application has a single user, so one Workspace per running app is enough.
It holds no web logic, only the images the user is working on.
"""

import numpy as np

from app.core.operations import Operation, apply_operation
from app.pipeline.difference import DifferenceParams, DifferenceResult, run_difference
from app.pipeline.image_pipeline import PipelineParams, Step, run_pipeline
from app.pipeline.segmentation import SegmentationParams, SegmentationResult, run_segmentation


class Workspace:
    def __init__(self) -> None:
        self.input: np.ndarray | None = None
        self.result: np.ndarray | None = None
        # Named copies of earlier inputs, e.g. "A" and "B" for the lighting test.
        self.snapshots: dict[str, np.ndarray] = {}
        # B - A of the snapshots; None until computed or after A / B change.
        self.difference: DifferenceResult | None = None
        # Parameters that produced the current result; defaults = no change.
        self.params = PipelineParams()
        # Segmentation of the current result; None until it is run.
        self.segmentation_params = SegmentationParams()
        self.segmentation: SegmentationResult | None = None

    def set_input(self, image: np.ndarray) -> None:
        # Copies, so later changes to the caller's array cannot affect the workspace.
        self.input = image.copy()
        self.result = image.copy()
        # Parameters of the previous image (e.g. its ROI) may not fit the new one.
        self.params = PipelineParams()
        self.segmentation = None

    def require_input(self) -> np.ndarray:
        if self.input is None:
            raise LookupError("No input image. Load an image, a video frame or a camera frame.")
        return self.input

    def require_result(self) -> np.ndarray:
        if self.result is None:
            raise LookupError("No result image. Load an input image first.")
        return self.result

    def apply(self, operation: Operation) -> None:
        # Always computed from the input, so operations do not stack up.
        self.result = apply_operation(self.require_input(), operation)
        self.segmentation = None

    def apply_pipeline(self, params: PipelineParams) -> list[Step]:
        """Compute the result from the input with all parameters; return the steps."""
        pipeline_result = run_pipeline(self.require_input(), params)
        # Stored only after success, so a failed step leaves the old result and params.
        self.result = pipeline_result.image
        self.params = params
        # The mask belonged to the old result (it may even have another size).
        self.segmentation = None
        return pipeline_result.steps

    def reset(self) -> None:
        self.result = self.require_input().copy()
        self.params = PipelineParams()
        self.segmentation = None

    def apply_segmentation(self, params: SegmentationParams) -> SegmentationResult:
        """Segment the current result; stored only after success, like the pipeline."""
        segmentation = run_segmentation(self.require_result(), params)
        self.segmentation = segmentation
        self.segmentation_params = params
        return segmentation

    def require_segmentation(self) -> SegmentationResult:
        if self.segmentation is None:
            raise LookupError("No mask yet. Run the segmentation first.")
        return self.segmentation

    def store_snapshot(self, name: str) -> np.ndarray:
        """Keep a copy of the current input under a name and return it."""
        snapshot = self.require_input().copy()
        self.snapshots[name] = snapshot
        self.difference = None
        return snapshot

    def set_snapshot(self, name: str, image: np.ndarray) -> None:
        """Store an image under a name directly (e.g. a reference loaded from a file)."""
        self.snapshots[name] = image.copy()
        self.difference = None

    def require_snapshot(self, name: str) -> np.ndarray:
        if name not in self.snapshots:
            raise LookupError(f"Nothing stored as {name} yet.")
        return self.snapshots[name]

    def apply_difference(self, params: DifferenceParams) -> DifferenceResult:
        """B - A of the stored snapshots (A = reference)."""
        difference = run_difference(self.require_snapshot("A"), self.require_snapshot("B"), params)
        self.difference = difference
        return difference

    def require_difference(self) -> DifferenceResult:
        if self.difference is None:
            raise LookupError("No difference yet. Store A and B, then compute the difference.")
        return self.difference
