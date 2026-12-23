"""1x1 transparent tracking pixels and cache-busting headers."""

import struct
import zlib

# Standard 43-byte 1x1 transparent GIF89a.
TRANSPARENT_GIF_1X1 = bytes(
    [
        0x47,
        0x49,
        0x46,
        0x38,
        0x39,
        0x61,  # GIF89a
        0x01,
        0x00,
        0x01,
        0x00,  # 1x1
        0x80,
        0x00,
        0x00,  # global color table, 2 colors
        0x00,
        0x00,
        0x00,  # color 0: black
        0xFF,
        0xFF,
        0xFF,  # color 1: white
        0x21,
        0xF9,
        0x04,
        0x01,
        0x00,
        0x00,
        0x00,
        0x00,  # graphic control ext (transparent)
        0x2C,
        0x00,
        0x00,
        0x00,
        0x00,
        0x01,
        0x00,
        0x01,
        0x00,
        0x00,  # image descriptor
        0x02,
        0x02,
        0x44,
        0x01,
        0x00,  # image data
        0x3B,  # trailer
    ]
)


def _build_png() -> bytes:
    """Build a minimal 1x1 transparent RGBA PNG at import time."""

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)  # 1x1, 8-bit RGBA
    idat = zlib.compress(b"\x00\x00\x00\x00\x00")  # filter byte + RGBA all-zero
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


TRANSPARENT_PNG_1X1 = _build_png()

PIXEL_BYTES = {"gif": TRANSPARENT_GIF_1X1, "png": TRANSPARENT_PNG_1X1}
PIXEL_MEDIA_TYPES = {"gif": "image/gif", "png": "image/png"}

# Headers that prevent mail clients / proxies from caching the pixel.
NO_CACHE_HEADERS = {
    "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
    "Pragma": "no-cache",
    "Expires": "0",
}
