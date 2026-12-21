import struct
import zlib

from argos.evaluation.probe.geometry import PixelBox

SIGNATURE = b"\x89PNG\r\n\x1a\n"
BYTES_PER_BGRA_PIXEL = 4
BYTES_PER_RGB_PIXEL = 3
COLOR_TYPE_RGB = 2
BIT_DEPTH = 8
PIXEL_TOLERANCE_LEVELS = 16


def crop_to_rgb(bgra: bytes, frame_width: int, box: PixelBox) -> bytes:
    rows: list[bytes] = []
    for row in range(box.top, box.bottom):
        start = (row * frame_width + box.left) * BYTES_PER_BGRA_PIXEL
        source = bgra[start : start + box.width * BYTES_PER_BGRA_PIXEL]
        converted = bytearray(box.width * BYTES_PER_RGB_PIXEL)
        converted[0::3] = source[2::4]
        converted[1::3] = source[1::4]
        converted[2::3] = source[0::4]
        rows.append(bytes(converted))
    return b"".join(rows)


def encode_png(rgb: bytes, width: int, height: int) -> bytes:
    stride = width * BYTES_PER_RGB_PIXEL
    scanlines = b"".join(b"\x00" + rgb[row * stride : (row + 1) * stride] for row in range(height))
    header = struct.pack(">IIBBBBB", width, height, BIT_DEPTH, COLOR_TYPE_RGB, 0, 0, 0)
    return SIGNATURE + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(scanlines)) + chunk(b"IEND", b"")


def chunk(kind: bytes, data: bytes) -> bytes:
    checksum = zlib.crc32(kind + data)
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", checksum)


def changed_share(first: bytes, second: bytes, tolerance: int = PIXEL_TOLERANCE_LEVELS) -> float:
    if len(first) != len(second) or not first:
        raise ValueError("both images must have the same size and not be empty")
    differing = sum(
        1 for before, after in zip(first[0::3], second[0::3], strict=True) if abs(before - after) > tolerance
    )
    return differing / (len(first) // BYTES_PER_RGB_PIXEL)
