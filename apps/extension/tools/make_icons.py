"""Draw the Shala Qazaq logo with the standard library only.

A dark rounded square with the Kazakh letter қ: white strokes, and a green tail, the part the
keyboard puts back. One set of shapes gives every file:

- the extension icons, `apps/extension/icons/icon-{16,32,48,128}.png`;
- the site icons, `apps/playground/static/icon.svg`, `icon-32.png` and `icon-180.png`.

Usage (from the repo root):
    python apps/extension/tools/make_icons.py
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ICONS = ROOT / "apps" / "extension" / "icons"
SITE = ROOT / "apps" / "playground" / "static"
SIZES = (16, 32, 48, 128)
SITE_SIZES = (32, 180)
SAMPLES = 4  # per side, for smooth edges

Color = tuple[int, int, int]
GROUND: Color = (0x0C, 0x0D, 0x0D)
INK: Color = (0xFF, 0xFF, 0xFF)
GREEN: Color = (0x34, 0xD5, 0x9A)
CORNER = 0.22
STROKE = 0.11
# Strokes of қ in a 0..1 square: (x1, y1, x2, y2) with round ends, and the colour.
STROKES: list[tuple[tuple[float, float, float, float], Color]] = [
    ((0.33, 0.20, 0.33, 0.68), INK),  # stem
    ((0.33, 0.47, 0.63, 0.20), INK),  # upper arm, from the stem
    ((0.45, 0.37, 0.65, 0.68), INK),  # lower leg, from the arm
    ((0.65, 0.68, 0.65, 0.83), GREEN),  # the tail that makes к a қ, from the leg's end
]


def in_square(x: float, y: float) -> bool:
    """Inside the rounded background square."""
    cx = min(max(x, CORNER), 1 - CORNER)
    cy = min(max(y, CORNER), 1 - CORNER)
    return (x - cx) ** 2 + (y - cy) ** 2 <= CORNER**2


def on_stroke(x: float, y: float, line: tuple[float, float, float, float]) -> bool:
    """Within half the stroke width of the segment: a line with round ends."""
    x1, y1, x2, y2 = line
    dx, dy = x2 - x1, y2 - y1
    t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)))
    return (x - x1 - t * dx) ** 2 + (y - y1 - t * dy) ** 2 <= (STROKE / 2) ** 2


def color_at(x: float, y: float) -> Color | None:
    if not in_square(x, y):
        return None
    color = GROUND
    for line, fill in STROKES:
        if on_stroke(x, y, line):
            color = fill
    return color


def pixel(px: int, py: int, size: int) -> bytes:
    total = [0, 0, 0]
    alpha = 0
    for sy in range(SAMPLES):
        for sx in range(SAMPLES):
            color = color_at((px + (sx + 0.5) / SAMPLES) / size, (py + (sy + 0.5) / SAMPLES) / size)
            if color:
                total = [sum(pair) for pair in zip(total, color, strict=True)]
                alpha += 1
    if not alpha:
        return bytes(4)
    return bytes([*(channel // alpha for channel in total), 255 * alpha // SAMPLES**2])


def png(size: int) -> bytes:
    rows = b"".join(b"\x00" + b"".join(pixel(x, y, size) for x in range(size)) for y in range(size))

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)  # 8-bit RGBA
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(rows, 9))
        + chunk(b"IEND", b"")
    )


def hex_color(color: Color) -> str:
    return "#" + "".join(f"{channel:02x}" for channel in color)


def svg() -> str:
    """The same shapes as the PNGs, on a 128 grid."""

    def scaled(value: float) -> str:
        return f"{value * 128:g}"

    lines = [
        f'<line x1="{scaled(x1)}" y1="{scaled(y1)}" x2="{scaled(x2)}" y2="{scaled(y2)}" '
        f'stroke="{hex_color(fill)}"/>'
        for (x1, y1, x2, y2), fill in STROKES
    ]
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">\n'
        f'  <rect width="128" height="128" rx="{scaled(CORNER)}" fill="{hex_color(GROUND)}"/>\n'
        f'  <g stroke-width="{scaled(STROKE)}" stroke-linecap="round">\n'
        + "".join(f"    {line}\n" for line in lines)
        + "  </g>\n</svg>\n"
    )


def main() -> None:
    ICONS.mkdir(exist_ok=True)
    for size in SIZES:
        (ICONS / f"icon-{size}.png").write_bytes(png(size))
        print(f"apps/extension/icons/icon-{size}.png")
    for size in SITE_SIZES:
        (SITE / f"icon-{size}.png").write_bytes(png(size))
        print(f"apps/playground/static/icon-{size}.png")
    (SITE / "icon.svg").write_text(svg(), "utf-8")
    print("apps/playground/static/icon.svg")


if __name__ == "__main__":
    main()
