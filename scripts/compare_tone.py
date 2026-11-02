#!/usr/bin/env python3
"""Prints the P03 comparison table: every sample image with every correction.

Parameters come from the JSON files in config/, the same format the application
saves and loads, so every row can be repeated in the interface.
Usage: uv run python scripts/compare_tone.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config.params_io import load_params  # noqa: E402
from app.core.image_io import load_image  # noqa: E402
from app.pipeline.image_pipeline import PipelineParams  # noqa: E402
from app.pipeline.tone_comparison import measure  # noqa: E402

IMAGES = ("bazowy", "ciemny", "cien")
# Name of a row -> config file; {image} stands for the name of the image.
CONFIGS = {
    "common tone": "tone_common",
    "own tone": "tone_{image}",
    "equalizeHist": "equalize_global",
    "CLAHE 2 / 8x8": "equalize_clahe",
    "harmful tone": "tone_harmful",
    "harmful CLAHE": "equalize_clahe_harmful",
}


def print_row(image: str, variant: str, params: PipelineParams) -> None:
    base = load_image(ROOT / "data" / "samples" / f"{image}.png")
    row = measure(base, params)
    print(
        f"{image:<8}{variant:<15}{row.mean:>6.1f}{row.black_percent:>7.2f}{row.white_percent:>8.2f}"
        f"{row.minimum:>5}{row.peak:>6}{row.maximum:>5}"
    )


def main() -> None:
    print(
        f"{'Image':<8}{'Variant':<15}{'Mean':>6}{'% = 0':>7}{'% = 255':>8}"
        f"{'Min':>5}{'Peak':>6}{'Max':>5}"
    )
    for image in IMAGES:
        print_row(image, "input", PipelineParams())
        for variant, config in CONFIGS.items():
            path = ROOT / "config" / f"{config.format(image=image)}.json"
            print_row(image, variant, load_params(path))


if __name__ == "__main__":
    main()
