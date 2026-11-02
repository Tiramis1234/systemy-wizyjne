import numpy as np
import pytest

from app.core.errors import InvalidParameterError, UnsupportedImageError
from app.core.tone import adjust_tone


def gray_pixel(value: int) -> np.ndarray:
    return np.array([[value]], dtype=np.uint8)


def test_defaults_change_nothing() -> None:
    every_level = np.arange(256, dtype=np.uint8).reshape(16, 16)

    assert np.array_equal(adjust_tone(every_level, 1.0, 1.0, 0), every_level)


def test_brightness_above_255_is_clipped_not_wrapped() -> None:
    # In uint8 arithmetic 250 + 20 would wrap around to 14.
    assert adjust_tone(gray_pixel(250), 1.0, 1.0, 20)[0, 0] == 255


def test_brightness_below_0_is_clipped_not_wrapped() -> None:
    # In uint8 arithmetic 10 - 20 would wrap around to 246.
    assert adjust_tone(gray_pixel(10), 1.0, 1.0, -20)[0, 0] == 0


def test_contrast_multiplies_values() -> None:
    assert adjust_tone(gray_pixel(100), 1.0, 1.5, 0)[0, 0] == 150


def test_contrast_above_255_is_clipped() -> None:
    assert adjust_tone(gray_pixel(200), 1.0, 2.0, 0)[0, 0] == 255


def test_gamma_below_1_brightens() -> None:
    # 255 * (64 / 255) ** 0.5 = 127.75
    assert adjust_tone(gray_pixel(64), 0.5, 1.0, 0)[0, 0] == 128


def test_gamma_above_1_darkens() -> None:
    # 255 * (128 / 255) ** 2 = 64.25
    assert adjust_tone(gray_pixel(128), 2.0, 1.0, 0)[0, 0] == 64


@pytest.mark.parametrize("gamma", [0.1, 1.0, 5.0])
def test_gamma_keeps_black_and_white(gamma: float) -> None:
    assert adjust_tone(gray_pixel(0), gamma, 1.0, 0)[0, 0] == 0
    assert adjust_tone(gray_pixel(255), gamma, 1.0, 0)[0, 0] == 255


def test_order_is_gamma_contrast_brightness_with_one_clip_at_the_end() -> None:
    # 255 * (200 / 255) ** 0.5 = 225.83; * 2 = 451.66; - 300 = 151.66.
    # A clip after contrast would give 255 - 300 = 0 instead.
    assert adjust_tone(gray_pixel(200), 0.5, 2.0, -300)[0, 0] == 152


def test_result_is_uint8_and_input_is_not_changed() -> None:
    image = np.full((2, 2, 3), 100, dtype=np.uint8)
    original = image.copy()

    result = adjust_tone(image, 0.5, 2.0, 10)

    assert result.dtype == np.uint8
    assert np.array_equal(image, original)


def test_alpha_channel_is_kept_unchanged() -> None:
    image = np.full((2, 2, 4), (100, 100, 100, 7), dtype=np.uint8)

    result = adjust_tone(image, 1.0, 1.0, 50)

    assert result.shape == (2, 2, 4)
    assert result[0, 0].tolist() == [150, 150, 150, 7]


@pytest.mark.parametrize("gamma", [0, -1])
def test_non_positive_gamma_is_rejected(gamma: float) -> None:
    with pytest.raises(InvalidParameterError, match="[Gg]amma"):
        adjust_tone(gray_pixel(10), gamma, 1.0, 0)


def test_only_8_bit_images_are_accepted() -> None:
    with pytest.raises(UnsupportedImageError, match="8-bit"):
        adjust_tone(np.zeros((2, 2), dtype=np.uint16), 1.0, 1.0, 0)
