"""Generate the placeholder brand icons.

Run in WSL: uv run --no-project --with pillow python scripts/make_icon.py
Writes brand/icon.png (256 px) and brand/icon@2x.png (512 px).
"""

from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / (
    "custom_components/roborock_clean_history/brand"
)
BACKGROUND = (3, 169, 244, 255)
FOREGROUND = (255, 255, 255, 255)
SCALE = 4  # draw large, then downsample for smooth edges


def draw_icon(size: int) -> Image.Image:
    big = size * SCALE
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, big - 1, big - 1), big // 5, fill=BACKGROUND)
    centre = big / 2
    # Clock face (history) with hands.
    radius = big * 0.30
    width = int(big * 0.06)
    draw.ellipse(
        (centre - radius, centre - radius, centre + radius, centre + radius),
        outline=FOREGROUND,
        width=width,
    )
    draw.line((centre, centre, centre, centre - radius * 0.65), FOREGROUND, width)
    draw.line((centre, centre, centre + radius * 0.5, centre), FOREGROUND, width)
    # Small dot in the middle, like a vacuum robot seen from above.
    dot = width * 0.9
    draw.ellipse(
        (centre - dot, centre - dot, centre + dot, centre + dot), fill=FOREGROUND
    )
    return image.resize((size, size), Image.LANCZOS)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    draw_icon(256).save(OUT / "icon.png")
    draw_icon(512).save(OUT / "icon@2x.png")


if __name__ == "__main__":
    main()
