"""Saving the current geometry parameters to JSON and loading them back."""

from pathlib import Path

from fastapi import APIRouter

from app.api.dependencies import WorkspaceDep
from app.api.schemas import PathRequest, SavedResponse
from app.config.params_io import load_params, save_params
from app.pipeline.geometry_pipeline import GeometryParams

router = APIRouter(prefix="/api/config", tags=["config"])


@router.post("/save")
def save_config(request: PathRequest, workspace: WorkspaceDep) -> SavedResponse:
    """Save the parameters of the current result (the last ones that worked)."""
    path = Path(request.path)
    save_params(workspace.params, path)
    return SavedResponse(path=str(path))


@router.post("/load")
def load_config(request: PathRequest) -> GeometryParams:
    """Read and validate a file; the interface then applies the parameters."""
    return load_params(Path(request.path))
