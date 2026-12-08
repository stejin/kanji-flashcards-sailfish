#!/usr/bin/env python3
"""Render the Harbour cover; requires Pillow and an Arial or DejaVu font."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT, SCALE = 1080, 540, 2


def find_font(bold=False):
    candidates = (
        ["/System/Library/Fonts/Supplemental/Arial Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        if bold else
        ["/System/Library/Fonts/Supplemental/Arial.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    )
    for name in candidates:
        if Path(name).is_file():
            return name
    raise FileNotFoundError("Supply --font and --bold-font for installed fonts")


def render(font_path, bold_path):
    image = Image.new("RGB", (WIDTH * SCALE, HEIGHT * SCALE))
    pixels = image.load()
    for y in range(image.height):
        for x in range(image.width):
            glow = max(0, 1 - ((x / SCALE - 140) / 850) ** 2
                       - ((y / SCALE - 460) / 620) ** 2)
            pixels[x, y] = (int(7 + 4 * glow), int(17 + 31 * glow),
                            int(29 + 33 * glow))
    draw = ImageDraw.Draw(image)

    def points(values):
        return [(round((57 + x * 3.5) * SCALE),
                 round((91 + y * 3.5) * SCALE)) for x, y in values]

    # Original layered-card design and hand-drawn glyph from generate_icons.py.
    draw.polygon(points([(23, 9), (89, 20), (77, 91), (11, 80)]),
                 fill=(70, 158, 167))
    draw.polygon(points([(14, 17), (82, 17), (82, 91), (14, 91)]),
                 fill=(22, 83, 108))
    strokes = [
        ((48, 29), (51, 34)), ((29, 40), (27, 49)),
        ((29, 40), (69, 40)), ((69, 40), (67, 49)),
        ((37, 53), (60, 53)), ((60, 53), (49, 62)),
        ((49, 62), (49, 78)), ((49, 78), (42, 77)),
        ((29, 65), (68, 65)),
    ]
    radius = 1.7 * 3.5 * SCALE
    for stroke in strokes:
        ends = points(stroke)
        draw.line(ends, fill=(250, 250, 250), width=round(radius * 2))
        for x, y in ends:
            draw.ellipse((x - radius, y - radius, x + radius, y + radius),
                         fill=(250, 250, 250))

    def text(x, y, value, size, color, bold=False):
        font = ImageFont.truetype(bold_path if bold else font_path, size * SCALE)
        box = draw.textbbox((x * SCALE, y * SCALE), value, font=font)
        if box[2] > (WIDTH - 40) * SCALE:
            raise ValueError("Cover text exceeds right-hand safe margin")
        draw.text((x * SCALE, y * SCALE), value, font=font, fill=color)

    text(440, 140, "Kanji", 66, (248, 250, 252), bold=True)
    text(440, 215, "Flashcards", 66, (248, 250, 252), bold=True)
    text(444, 322, "13,108 kanji. Works offline.", 26, (190, 208, 219))
    text(444, 377, "Native for Sailfish OS", 22, (79, 199, 211))
    return image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font")
    parser.add_argument("--bold-font")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "store/cover-1080x540.png")
    args = parser.parse_args()
    image = render(args.font or find_font(), args.bold_font or find_font(True))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    image.save(args.output, optimize=True)
    print(args.output)


if __name__ == "__main__":
    main()
