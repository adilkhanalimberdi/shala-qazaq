"""Draw the extension icons (16, 32, 48, 128 px) with the standard library only.

A black rounded square with two lines of text and a green suggestion pill under them.

Usage (from the repo root):
    python apps/extension/tools/make_icons.py
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

ICONS = Path(__file__).resolve().parent.parent / "icons"
SIZES = (16, 32, 48, 128)
SAMPLES = 4  # per side, for smooth edges

Color = tuple[int, int, int]
# (left, top, right, bottom, corner radius) in a 0..1 square, and the fill.
SHAPES: list[tuple[tuple[float, float, float, float, float], Color]] = [
    ((0.0, 0.0, 1.0, 1.0, 0.22), (0x0C, 0x0D, 0x0D)),
    ((0.2, 0.22, 0.8, 0.34, 0.06), (0xFF, 0xFF, 0xFF)),
    ((0.2, 0.44, 0.62, 0.56, 0.06), (0x8A, 0x8F, 0x98)),
    ((0.2, 0.66, 0.8, 0.82, 0.08), (0x34, 0xD5, 0x9A)),
]


def inside(x: float, y: float, box: tuple[float, float, float, float, float]) -> bool:
    left, top, right, bottom, radius = box
    if not (left <= x <= right and top <= y <= bottom):
        return False
    # Distance to the nearest corner centre decides the rounded corners.
    cx = min(max(x, left + radius), right - radius)
    cy = min(max(y, top + radius), bottom - radius)
    return (x - cx) ** 2 + (y - cy) ** 2 <= radius**2


def pixel(px: int, py: int, size: int) -> bytes:
    total = [0, 0, 0]
    alpha = 0
    for sy in range(SAMPLES):
        for sx in range(SAMPLES):
            x = (px + (sx + 0.5) / SAMPLES) / size
            y = (py + (sy + 0.5) / SAMPLES) / size
            color = None
            for box, fill in SHAPES:
                if inside(x, y, box):
                    color = fill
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


def main() -> None:
    ICONS.mkdir(exist_ok=True)
    for size in SIZES:
        (ICONS / f"icon-{size}.png").write_bytes(png(size))
        print(f"icons/icon-{size}.png")


if __name__ == "__main__":
    main()
