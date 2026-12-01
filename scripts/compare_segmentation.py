#!/usr/bin/env python3
"""Prints the P05 comparison table: every segmentation config on both lightings.

Parameters come from the JSON files in config/, the same format the application
saves and loads, so every row can be repeated in the interface.

The data has no ready masks, so reference masks are built from bazowy.png: the
scene has flat colors (one exact BGR value per object and for the background),
so "not background" and "this color" give exact masks. cien.png is the same
scene with a light gradient, so the same references are valid for it.

Usage: uv run python scripts/compare_segmentation.py
"""

import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config.params_io import load_model  # noqa: E402
from app.core.image_io import load_image  # noqa: E402
from app.core.segmentation import compare_masks  # noqa: E402
from app.pipeline.segmentation import SegmentationParams, run_segmentation  # noqa: E402

SAMPLES = ROOT / "data" / "samples"
IMAGES = ("bazowy", "cien")

# Exact BGR values in bazowy.png (checked with np.unique: the image has 6 colors).
BACKGROUND_BGR = (224, 234, 234)
RED_BGR = (40, 40, 205)
# A pixel this saturated is colored: background S = 11, gray objects S = 0,
# colored objects S >= 179.
COLORED_MIN_S = 100

# Config -> which reference it is compared with.
CONFIGS = {
    "segment_manual": "objects",
    "segment_manual_cien": "objects",
    "segment_otsu": "objects",
    "segment_adaptive": "objects",
    "segment_hsv_colored": "colored",
    "segment_hsv_red": "red",
    "segment_hsv_red_narrow": "red",
    "segment_gray_objects": "gray objects",
}


def as_mask(selected: np.ndarray) -> np.ndarray:
    return np.where(selected, 255, 0).astype(np.uint8)


def reference_masks() -> dict[str, np.ndarray]:
    base = load_image(SAMPLES / "bazowy.png")
    saturation = cv2.cvtColor(base, cv2.COLOR_BGR2HSV)[:, :, 1]
    objects = np.any(base != BACKGROUND_BGR, axis=2)
    colored = saturation >= COLORED_MIN_S
    return {
        "objects": as_mask(objects),
        "colored": as_mask(colored),
        "red": as_mask(np.all(base == RED_BGR, axis=2)),
        "gray objects": as_mask(objects & ~colored),
    }


def load_config(name: str) -> SegmentationParams:
    return load_model(SegmentationParams, ROOT / "config" / f"{name}.json")


def main() -> None:
    references = reference_masks()
    print(
        f"{'Image':<8}{'Config':<24}{'Reference':<14}{'Otsu':>5}{'Mask %':>8}"
        f"{'IoU':>7}{'Prec.':>7}{'Recall':>7}"
    )
    for image_name in IMAGES:
        image = load_image(SAMPLES / f"{image_name}.png")
        for config, reference in CONFIGS.items():
            result = run_segmentation(image, load_config(config))
            scores = compare_masks(result.mask, references[reference])
            otsu = result.otsu_thresholds.get("first mask", "-")
            print(
                f"{image_name:<8}{config:<24}{reference:<14}{otsu:>5}{result.white_percent:>8.2f}"
                f"{scores.iou:>7.3f}{scores.precision:>7.3f}{scores.recall:>7.3f}"
            )


if __name__ == "__main__":
    main()
