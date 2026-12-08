#!/usr/bin/env python3
"""Render the original flashcard icon without third-party imaging libraries."""
from pathlib import Path
import struct
import zlib

ROOT = Path(__file__).resolve().parents[1]


def in_polygon(x, y, points):
    inside = False
    previous = points[-1]
    for point in points:
        x1, y1 = previous
        x2, y2 = point
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
        previous = point
    return inside


def near_segment(x, y, a, b, radius):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy)))
    return (x - a[0] - t * dx) ** 2 + (y - a[1] - t * dy) ** 2 <= radius * radius


def pixel(x, y):
    # Layered flashcards, with a hand-drawn 字 glyph.
    color = (0, 0, 0, 0)
    if in_polygon(x, y, [(23, 9), (89, 20), (77, 91), (11, 80)]):
        color = (70, 158, 167, 255)
    if 14 <= x <= 82 and 17 <= y <= 91:
        color = (22, 83, 108, 255)
    strokes = [
        ((48, 29), (51, 34)),
        ((29, 40), (27, 49)),
        ((29, 40), (69, 40)),
        ((69, 40), (67, 49)),
        ((37, 53), (60, 53)),
        ((60, 53), (49, 62)),
        ((49, 62), (49, 78)),
        ((49, 78), (42, 77)),
        ((29, 65), (68, 65)),
    ]
    if any(near_segment(x, y, a, b, 1.7) for a, b in strokes):
        color = (250, 250, 250, 255)
    return color


def png(size):
    image = bytearray()
    for row in range(size):
        image.append(0)  # PNG filter: none.
        for col in range(size):
            samples = [pixel((col + dx / 4 + 0.125) * 100 / size,
                             (row + dy / 4 + 0.125) * 100 / size)
                       for dy in range(4) for dx in range(4)]
            image.extend(sum(sample[c] for sample in samples) // 16 for c in range(4))

    def chunk(name, data):
        return (struct.pack(">I", len(data)) + name + data
                + struct.pack(">I", zlib.crc32(name + data) & 0xFFFFFFFF))

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(image), 9)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    for size in (86, 108, 128, 172):
        output = ROOT / "icons" / f"{size}x{size}" / "harbour-kanjiflashcards.png"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(png(size))
        print(output.relative_to(ROOT))
