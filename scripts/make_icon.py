"""Generate the Roborock Dashboard brand images.

Run in WSL: uv run --no-project --with pillow python scripts/make_icon.py
Writes into brand/: icon.png (256 px), icon@2x.png (512 px), logo.png (128 px
high), logo@2x.png, and dark_logo.png / dark_logo@2x.png with light text for
dark backgrounds. The coloured tile is readable on dark backgrounds as it is,
so there are no dark icons. All artwork is original and drawn from simple
shapes: a robot vacuum seen from above inside a gauge arc, with a small bar
chart below it.
"""

import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / (
    "custom_components/roborock_dashboard/brand"
)
FONTS = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "DejaVuSans-Bold.ttf",
)
TEXT = "Roborock Dashboard"
TILE_TOP = (30, 120, 214)
TILE_BOTTOM = (13, 172, 170)
WHITE = (255, 255, 255, 255)
DIM = (255, 255, 255, 90)
LID = (205, 232, 246, 255)
ACCENT = (20, 98, 168, 255)
TEXT_LIGHT_BG = (22, 52, 84, 255)
TEXT_DARK_BG = (234, 245, 250, 255)
SCALE = 4  # draw large, then downsample for smooth edges
LOGO_HEIGHT = 128
GAUGE_PROGRESS = 0.72


def font(size: float) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in FONTS:
        try:
            return ImageFont.truetype(path, round(size))
        except OSError:
            continue
    return ImageFont.load_default(size=round(size))


def circle(
    draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, **kw: Any
) -> None:
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), **kw)


def draw_tile(big: int) -> Image.Image:
    """The rounded square, painted with a blue to teal vertical gradient."""
    gradient = Image.new("RGBA", (big, big))
    gdraw = ImageDraw.Draw(gradient)
    for y in range(big):
        t = y / (big - 1)
        colour = tuple(
            round(a + (b - a) * t) for a, b in zip(TILE_TOP, TILE_BOTTOM, strict=True)
        )
        gdraw.line((0, y, big, y), fill=(*colour, 255))
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, big - 1, big - 1), big // 5, fill=255)
    tile = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    tile.paste(gradient, mask=mask)
    return tile


def draw_icon_big(big: int) -> Image.Image:
    image = draw_tile(big)
    # The dim part of the gauge is translucent, so it goes on its own layer.
    overlay = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    draw = ImageDraw.Draw(image)
    cx, cy = big * 0.5, big * 0.45
    # Gauge arc around the robot, open at the bottom; the lit part is the value.
    r_gauge, w_gauge = big * 0.355, big * 0.05
    box = (cx - r_gauge, cy - r_gauge, cx + r_gauge, cy + r_gauge)
    start, end = 130, 410
    split = start + (end - start) * GAUGE_PROGRESS
    odraw.arc(box, split, end, fill=DIM, width=round(w_gauge))
    draw.arc(box, start, split, fill=WHITE, width=round(w_gauge))
    caps = ((start, WHITE, draw), (split, WHITE, draw), (end, DIM, odraw))
    for angle, fill, target in caps:
        rad = math.radians(angle)
        circle(
            target,
            cx + (r_gauge - w_gauge / 2) * math.cos(rad),
            cy + (r_gauge - w_gauge / 2) * math.sin(rad),
            w_gauge / 2,
            fill=fill,
        )
    image = Image.alpha_composite(image, overlay)
    draw = ImageDraw.Draw(image)
    # Robot vacuum seen from above: body, bumper arc, lid and sensor dot.
    circle(draw, cx, cy, big * 0.225, fill=WHITE)
    r_bumper = big * 0.19
    draw.arc(
        (cx - r_bumper, cy - r_bumper, cx + r_bumper, cy + r_bumper),
        205,
        335,
        fill=ACCENT,
        width=round(big * 0.028),
    )
    ring = round(big * 0.014)
    circle(draw, cx, cy + big * 0.02, big * 0.105, outline=LID, width=ring)
    circle(draw, cx, cy + big * 0.02, big * 0.032, fill=ACCENT)
    # Bar chart in the opening of the gauge.
    bar_w, gap = big * 0.065, big * 0.03
    base = big * 0.885
    for i, height in enumerate((0.05, 0.095, 0.075, 0.125)):
        x0 = cx - (4 * bar_w + 3 * gap) / 2 + i * (bar_w + gap)
        draw.rounded_rectangle(
            (x0, base - big * height, x0 + bar_w, base),
            round(bar_w / 4),
            fill=WHITE,
        )
    return image


def draw_icon(size: int) -> Image.Image:
    return draw_icon_big(size * SCALE).resize((size, size), Image.Resampling.LANCZOS)


def text_width_units() -> float:
    """Width of the wordmark in logo units (the logo is 128 units high)."""
    return font(LOGO_HEIGHT * 0.3 * SCALE).getlength(TEXT) / SCALE


def draw_logo(scale: int, colour: tuple[int, int, int, int]) -> Image.Image:
    """Icon on the left, wordmark on the right; `scale` 1 gives 128 px high."""
    k = scale * SCALE  # logo units to big pixels
    icon_units = LOGO_HEIGHT * 0.92
    gap = LOGO_HEIGHT * 0.12
    margin = LOGO_HEIGHT * 0.04
    width_units = math.ceil(margin + icon_units + gap + text_width_units() + margin)
    image = Image.new("RGBA", (width_units * k, LOGO_HEIGHT * k), (0, 0, 0, 0))
    icon = draw_icon_big(round(icon_units * k))
    image.paste(icon, (round(margin * k), round((LOGO_HEIGHT - icon_units) / 2 * k)))
    draw = ImageDraw.Draw(image)
    draw.text(
        (round((margin + icon_units + gap) * k), LOGO_HEIGHT * k // 2),
        TEXT,
        font=font(LOGO_HEIGHT * 0.3 * k),
        fill=colour,
        anchor="lm",
    )
    return image.resize(
        (width_units * scale, LOGO_HEIGHT * scale), Image.Resampling.LANCZOS
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    draw_icon(256).save(OUT / "icon.png")
    draw_icon(512).save(OUT / "icon@2x.png")
    for scale, suffix in ((1, ""), (2, "@2x")):
        draw_logo(scale, TEXT_LIGHT_BG).save(OUT / f"logo{suffix}.png")
        draw_logo(scale, TEXT_DARK_BG).save(OUT / f"dark_logo{suffix}.png")


if __name__ == "__main__":
    main()
