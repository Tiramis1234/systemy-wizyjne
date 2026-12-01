#!/usr/bin/env python3
"""Saves the P05 illustrations to assets/: input | mask | masked image, with a caption.

Each picture is made with a config from config/ and the same functions the
application uses, so it shows exactly what the interface shows.
Usage: uv run python scripts/make_segmentation_assets.py
"""

import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from compare_segmentation import load_config, reference_masks  # noqa: E402

from app.core.image_io import load_image, save_image  # noqa: E402
from app.core.segmentation import compare_masks  # noqa: E402
from app.pipeline.segmentation import run_segmentation  # noqa: E402

ASSETS = ROOT / "assets"

# (output file, image, config, reference, caption)
PICTURES = (
    (
        "p05_correct_adaptive_cien.png",
        "cien",
        "segment_adaptive",
        "objects",
        "CORRECT: adaptive threshold (mean, block 201, C 10) on cien.png",
    ),
    (
        "p05_failure_otsu_cien.png",
        "cien",
        "segment_otsu",
        "objects",
        "FAILURE: Otsu on cien.png - one threshold for all, dark background on the left",
    ),
    (
        "p05_hsv_red_cien.png",
        "cien",
        "segment_hsv_red",
        "red",
        "HSV red: H 170-179 OR 0-10, S >= 100, V >= 50 on cien.png (common parameters)",
    ),
)

CAPTION_HEIGHT = 40  # px: room for one line of text above the panels
GAP = 8  # px between the panels
# Gray: a white or black gap would merge with the white / black parts of the mask.
GAP_GRAY = 128
CAPTION_GRAY = 40  # dark band, so the white text stands out
WHITE = (255, 255, 255)
# Plain Hershey font at scale 0.7: readable at the full 640 px panel width.
FONT = cv2.FONT_HERSHEY_SIMPLEX
FONT_SCALE = 0.7


def composite(image: np.ndarray, mask: np.ndarray, masked: np.ndarray, caption: str) -> np.ndarray:
    height = image.shape[0]
    gap = np.full((height, GAP, 3), GAP_GRAY, dtype=np.uint8)
    mask_bgr = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
    panels = np.hstack([image, gap, mask_bgr, gap, masked])
    caption_band = np.full((CAPTION_HEIGHT, panels.shape[1], 3), CAPTION_GRAY, dtype=np.uint8)
    cv2.putText(caption_band, caption, (10, 27), FONT, FONT_SCALE, WHITE, 1, cv2.LINE_AA)
    return np.vstack([caption_band, panels])


def main() -> None:
    references = reference_masks()
    for file_name, image_name, config, reference, caption in PICTURES:
        image = load_image(ROOT / "data" / "samples" / f"{image_name}.png")
        result = run_segmentation(image, load_config(config))
        iou = compare_masks(result.mask, references[reference]).iou
        picture = composite(image, result.mask, result.masked, f"{caption}  |  IoU {iou:.2f}")
        save_image(picture, ASSETS / file_name)
        print(f"Saved assets/{file_name} (IoU {iou:.3f})")


if __name__ == "__main__":
    main()
