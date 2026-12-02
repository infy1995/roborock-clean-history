"""Check the brand images without needing Pillow in the test environment."""

import struct
import zlib
from pathlib import Path

import pytest

BRAND = Path(__file__).resolve().parent.parent / (
    "custom_components/roborock_dashboard/brand"
)
RGBA = 6


def _read_png(name: str) -> tuple[int, int, int, int]:
    """Return width, height, colour type and the alpha of the top-left pixel."""
    data = (BRAND / name).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height, depth, colour = struct.unpack(">IIBB", data[16:26])
    assert depth == 8
    idat = b""
    pos = 8
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        if data[pos + 4 : pos + 8] == b"IDAT":
            idat += data[pos + 8 : pos + 8 + length]
        pos += 12 + length
    # Every PNG filter reduces to the raw bytes for the first pixel of the image.
    first_row = zlib.decompressobj().decompress(idat, 5)
    return width, height, colour, first_row[4]


def test_brand_images_have_required_sizes() -> None:
    assert _read_png("icon.png")[:2] == (256, 256)
    assert _read_png("icon@2x.png")[:2] == (512, 512)
    logo_w, logo_h = _read_png("logo.png")[:2]
    assert logo_h == 128
    assert logo_w > logo_h
    assert _read_png("logo@2x.png")[:2] == (logo_w * 2, logo_h * 2)
    assert _read_png("dark_logo.png")[:2] == (logo_w, logo_h)
    assert _read_png("dark_logo@2x.png")[:2] == (logo_w * 2, logo_h * 2)


@pytest.mark.parametrize(
    "name",
    [
        "icon.png",
        "icon@2x.png",
        "logo.png",
        "logo@2x.png",
        "dark_logo.png",
        "dark_logo@2x.png",
    ],
)
def test_brand_images_are_transparent_rgba(name: str) -> None:
    _, _, colour, corner_alpha = _read_png(name)
    assert colour == RGBA
    assert corner_alpha == 0
