from pathlib import Path

import pytest

from app.config.params_io import load_model, load_params, save_model, save_params
from app.core.errors import ConfigFormatError, ConfigLoadError, ConfigSaveError
from app.core.geometry import CanvasMode, FlipMode
from app.pipeline.image_pipeline import PipelineParams, Roi, RotationParams
from app.pipeline.marker_tracking import MarkerParams


def make_params() -> PipelineParams:
    return PipelineParams(
        roi=Roi(x=1, y=2, width=30, height=40),
        flip=FlipMode.VERTICAL,
        rotation=RotationParams(angle=12.5, canvas=CanvasMode.EXPANDED),
        background="#ff8800",
    )


def test_save_and_load_give_the_same_params(tmp_path: Path) -> None:
    path = tmp_path / "geometry.json"

    save_params(make_params(), path)

    assert load_params(path) == make_params()


def test_saved_file_is_readable_json(tmp_path: Path) -> None:
    path = tmp_path / "geometry.json"

    save_params(make_params(), path)

    text = path.read_text(encoding="utf-8")
    assert '"flip": "vertical"' in text  # indented, so it can be read and edited by hand


def test_missing_values_get_defaults(tmp_path: Path) -> None:
    # A file with only some parameters (e.g. written by hand) is still valid.
    path = tmp_path / "partial.json"
    path.write_text('{"quarter_turn": 180}', encoding="utf-8")

    params = load_params(path)

    assert params.quarter_turn == 180
    assert params.flip == FlipMode.NONE


def test_load_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigLoadError, match="does not exist"):
        load_params(tmp_path / "nothing.json")


@pytest.mark.parametrize("content", ["not json", '{"scale": {"factor": -1}}', "[1, 2]"])
def test_load_invalid_content_raises(tmp_path: Path, content: str) -> None:
    path = tmp_path / "bad.json"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ConfigFormatError):
        load_params(path)


def test_save_to_missing_directory_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigSaveError):
        save_params(make_params(), tmp_path / "no_such_dir" / "geometry.json")


def test_example_config_from_p02_still_loads() -> None:
    # Files saved before later stages added parameters must stay valid.
    params = load_params(Path("config/geometry_example.json"))

    assert params.rotation.angle == 30


def test_marker_params_survive_a_save_and_load(tmp_path: Path) -> None:
    path = tmp_path / "marker.json"
    params = MarkerParams(min_area=150, mirror=False)

    save_model(params, path)

    assert load_model(MarkerParams, path) == params
