from io import BytesIO

import pytest
from PIL import Image

from app.modules.storage import processing


def _encoded(image: Image.Image, fmt: str, **save: object) -> BytesIO:
    out = BytesIO()
    image.save(out, fmt, **save)
    out.seek(0)
    return out


def _thumbnail(source: BytesIO) -> Image.Image:
    data = processing.make_thumbnail(source)
    assert data is not None
    return Image.open(BytesIO(data))


@pytest.mark.parametrize(
    ("mode", "fmt"),
    [("RGB", "JPEG"), ("RGBA", "PNG"), ("P", "GIF"), ("CMYK", "TIFF"), ("1", "BMP")],
)
def test_small_webp_for_common_images(mode: str, fmt: str) -> None:
    result = _thumbnail(_encoded(Image.new(mode, (800, 400)), fmt))

    assert (result.format, result.size) == ("WEBP", (320, 160))


def test_camera_rotation_is_applied() -> None:
    exif = Image.Exif()
    exif[0x0112] = 6  # rotate 90 degrees to show
    result = _thumbnail(_encoded(Image.new("RGB", (800, 400)), "JPEG", exif=exif))

    assert result.size == (160, 320)


def test_16_bit_microscope_image_is_stretched_not_clipped() -> None:
    image = Image.new("I;16", (100, 100), 1000)
    image.paste(3000, (50, 0, 100, 100))

    result = _thumbnail(_encoded(image, "TIFF")).convert("L")
    low, high = result.getextrema()

    assert isinstance(low, int) and isinstance(high, int)
    assert low < 10 and high > 245


def test_not_an_image_and_too_many_pixels(monkeypatch: pytest.MonkeyPatch) -> None:
    assert processing.make_thumbnail(BytesIO(b"not an image")) is None

    monkeypatch.setattr(processing, "MAX_SOURCE_PIXELS", 100)
    assert processing.make_thumbnail(_encoded(Image.new("RGB", (20, 20)), "PNG")) is None
