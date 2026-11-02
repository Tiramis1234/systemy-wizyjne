import numpy as np
import pytest

from app.core.errors import UnsupportedImageError
from app.core.histogram import (
    INTENSITY_BINS,
    common_scale,
    intensity_histograms,
)


def test_color_image_gets_gray_and_three_channels_in_256_bins() -> None:
    image = np.zeros((4, 4, 3), dtype=np.uint8)

    histograms = intensity_histograms(image)

    assert INTENSITY_BINS == 256
    assert list(histograms) == ["gray", "b", "g", "r"]
    assert all(len(values) == 256 for values in histograms.values())


def test_values_are_percent_of_pixels_in_the_right_bin() -> None:
    image = np.zeros((2, 2, 3), dtype=np.uint8)
    image[:, :, 2] = 200  # R = 200 everywhere
    image[0, 0, 0] = 255  # one of four pixels has B = 255

    histograms = intensity_histograms(image)

    assert histograms["r"][200] == 100
    assert histograms["b"][255] == 25
    assert histograms["b"][0] == 75
    assert histograms["g"][0] == 100


def test_percent_does_not_depend_on_image_size() -> None:
    small = np.full((2, 2), 7, dtype=np.uint8)
    large = np.full((20, 40), 7, dtype=np.uint8)

    assert intensity_histograms(small) == intensity_histograms(large)


def test_gray_image_gets_only_the_gray_histogram() -> None:
    image = np.full((2, 2), 50, dtype=np.uint8)

    histograms = intensity_histograms(image)

    assert list(histograms) == ["gray"]
    assert histograms["gray"][50] == 100


def test_alpha_is_not_counted() -> None:
    image = np.full((2, 2, 4), (10, 20, 30, 99), dtype=np.uint8)

    assert list(intensity_histograms(image)) == ["gray", "b", "g", "r"]


def test_every_histogram_sums_to_100_percent() -> None:
    image = np.arange(256, dtype=np.uint8).reshape(16, 16)

    assert sum(intensity_histograms(image)["gray"]) == pytest.approx(100)


def test_only_8_bit_images_are_accepted() -> None:
    with pytest.raises(UnsupportedImageError, match="8-bit"):
        intensity_histograms(np.zeros((2, 2), dtype=np.uint16))


def test_common_scale_is_the_highest_bar_of_all_histograms() -> None:
    first = {"gray": [10.0, 90.0], "b": [50.0, 50.0]}
    second = {"gray": [20.0, 80.0]}

    assert common_scale(first, second) == 90.0
