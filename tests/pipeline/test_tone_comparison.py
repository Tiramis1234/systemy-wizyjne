from pathlib import Path

import cv2
import numpy as np
import pytest

from app.config.params_io import load_params
from app.pipeline.image_pipeline import PipelineParams, ToneParams
from app.pipeline.tone_comparison import measure

SAMPLES = Path("data/samples")
CONFIG = Path("config")


def sample(name: str) -> np.ndarray:
    return cv2.imread(str(SAMPLES / f"{name}.png"))


def test_measure_gives_mean_and_exact_black_and_white_percent() -> None:
    gray = np.array([[0, 255], [100, 100]], dtype=np.uint8)
    base = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)

    row = measure(base, PipelineParams())

    assert row.mean == pytest.approx(113.75)
    assert row.black_percent == 25
    assert row.white_percent == 25
    assert (row.minimum, row.peak, row.maximum) == (0, 100, 255)


def test_measure_runs_the_pipeline() -> None:
    base = np.full((2, 2, 3), 100, dtype=np.uint8)

    assert measure(base, PipelineParams(tone=ToneParams(brightness=50))).mean == 150


@pytest.mark.parametrize(
    "name",
    [
        "tone_common",
        "tone_bazowy",
        "tone_ciemny",
        "tone_cien",
        "tone_harmful",
        "equalize_global",
        "equalize_clahe",
        "equalize_clahe_harmful",
    ],
)
def test_comparison_configs_are_valid(name: str) -> None:
    assert load_params(CONFIG / f"{name}.json") != PipelineParams()


def test_dark_image_is_the_base_image_scaled_down() -> None:
    # The reason why contrast alone is the right correction for ciemny.png.
    params = load_params(CONFIG / "tone_ciemny.json")

    corrected = measure(sample("ciemny"), params)

    assert corrected.mean == pytest.approx(measure(sample("bazowy"), PipelineParams()).mean, abs=3)
    assert corrected.white_percent == 0


def test_common_settings_clip_the_bright_base_image_but_not_the_dark_one() -> None:
    params = load_params(CONFIG / "tone_common.json")

    assert measure(sample("bazowy"), params).white_percent > 50
    assert measure(sample("ciemny"), params).white_percent == 0
