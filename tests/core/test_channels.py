import numpy as np
import pytest

from app.core.channels import Channel, channel_data, channel_preview, describe_channels
from app.core.errors import UnsupportedImageError


def filled(blue: int, green: int, red: int) -> np.ndarray:
    return np.full((4, 6, 3), (blue, green, red), dtype=np.uint8)


def test_bgr_channels_are_not_swapped() -> None:
    image = filled(10, 20, 30)

    assert channel_data(image, Channel.B).max() == 10
    assert channel_data(image, Channel.G).max() == 20
    assert channel_data(image, Channel.R).max() == 30


@pytest.mark.parametrize(
    ("color", "expected_hue"),
    [((0, 0, 255), 0), ((0, 255, 0), 60), ((255, 0, 0), 120)],
    ids=["red", "green", "blue"],
)
def test_hue_of_pure_colors_is_half_of_the_degrees(
    color: tuple[int, int, int], expected_hue: int
) -> None:
    image = filled(*color)

    assert channel_data(image, Channel.H).max() == expected_hue
    assert channel_data(image, Channel.S).max() == 255
    assert channel_data(image, Channel.V).max() == 255


def test_gray_pixel_has_no_saturation_and_its_value_is_the_brightness() -> None:
    image = filled(100, 100, 100)

    assert channel_data(image, Channel.S).max() == 0
    assert channel_data(image, Channel.V).max() == 100


def test_gray_channel_uses_luminance_weights() -> None:
    image = filled(0, 0, 255)

    # 0.299 * 255 = 76.2, so pure red is much darker than pure green would be.
    assert channel_data(image, Channel.GRAY).max() == 76


def test_hue_preview_is_scaled_to_the_full_range_but_data_is_not() -> None:
    image = filled(255, 255, 0)  # cyan: 180 degrees, stored as H = 90

    assert channel_data(image, Channel.H).max() == 90
    assert channel_preview(image, Channel.H).max() == round(90 * 255 / 179)


def test_preview_of_other_channels_equals_the_data() -> None:
    image = filled(10, 20, 30)

    assert np.array_equal(channel_preview(image, Channel.S), channel_data(image, Channel.S))
    assert np.array_equal(channel_preview(image, Channel.G), channel_data(image, Channel.G))


def test_alpha_channel_does_not_affect_the_color_channels() -> None:
    image = np.full((2, 2, 4), (0, 0, 255, 7), dtype=np.uint8)

    assert channel_data(image, Channel.R).max() == 255
    assert channel_data(image, Channel.H).max() == 0


def test_gray_image_has_only_the_gray_channel() -> None:
    image = np.full((2, 2), 50, dtype=np.uint8)

    assert [info.channel for info in describe_channels(image)] == [Channel.GRAY]
    assert channel_data(image, Channel.GRAY).max() == 50
    with pytest.raises(UnsupportedImageError, match="one channel"):
        channel_data(image, Channel.H)
    with pytest.raises(UnsupportedImageError, match="one channel"):
        channel_data(image, Channel.B)


def test_only_8_bit_images_are_accepted() -> None:
    image = np.zeros((2, 2, 3), dtype=np.uint16)

    with pytest.raises(UnsupportedImageError, match="8-bit"):
        channel_data(image, Channel.H)


def test_description_gives_the_data_range_and_real_values() -> None:
    image = filled(255, 255, 0)  # H = 90 everywhere

    infos = {info.channel: info for info in describe_channels(image)}

    assert list(infos) == [
        Channel.GRAY,
        Channel.B,
        Channel.G,
        Channel.R,
        Channel.H,
        Channel.S,
        Channel.V,
    ]
    hue = infos[Channel.H]
    assert (hue.range_min, hue.range_max) == (0, 179)
    assert (hue.min, hue.max, hue.mean) == (90, 90, 90.0)
    assert "255 / 179" in hue.preview_note
    assert infos[Channel.S].range_max == 255
    assert infos[Channel.S].preview_note == "preview = data"
