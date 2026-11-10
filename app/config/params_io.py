"""Saving and loading parameters as JSON files.

The parameters are Pydantic models (PipelineParams, MarkerParams), so the same
model that validates API requests also validates a loaded file: a file with a
wrong value is rejected with the same kind of message as a wrong request.
"""

from pathlib import Path

from pydantic import BaseModel, ValidationError

from app.core.errors import ConfigFormatError, ConfigLoadError, ConfigSaveError
from app.pipeline.image_pipeline import PipelineParams

# Indented JSON, so a saved file can be read and edited by hand.
JSON_INDENT = 2


def save_model(model: BaseModel, path: Path) -> None:
    try:
        path.write_text(model.model_dump_json(indent=JSON_INDENT), encoding="utf-8")
    except OSError as error:
        raise ConfigSaveError(f"Cannot write {path}: {error.strerror}") from error


def load_model[M: BaseModel](model_type: type[M], path: Path) -> M:
    """Read a file into the given kind of parameters, e.g. MarkerParams."""
    if not path.is_file():
        raise ConfigLoadError(f"Configuration file does not exist: {path}")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ConfigLoadError(f"Cannot read {path}: {error}") from error
    try:
        # Values missing in the file get their defaults from the model.
        return model_type.model_validate_json(text)
    except ValidationError as error:
        raise ConfigFormatError(f"Invalid configuration in {path}: {describe(error)}") from error


def save_params(params: PipelineParams, path: Path) -> None:
    save_model(params, path)


def load_params(path: Path) -> PipelineParams:
    return load_model(PipelineParams, path)


def describe(error: ValidationError) -> str:
    """One short line per problem, e.g. "scale.factor: Input should be greater than 0"."""
    lines = []
    for item in error.errors():
        field = ".".join(str(part) for part in item["loc"]) or "file"
        lines.append(f"{field}: {item['msg']}")
    return "; ".join(lines)
