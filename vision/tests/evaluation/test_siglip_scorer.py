import struct
import zlib
from pathlib import Path

import pytest

from argos.platform.config import REPOSITORY_ROOT

IMAGE_SIDE = 256
RED = (220, 20, 20)
BLUE = (20, 20, 220)
TEXTS = ("a solid red square", "a solid blue square")


def write_solid_png(path: Path, color: tuple[int, int, int]) -> None:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    row = b"\x00" + bytes(color) * IMAGE_SIDE
    header = struct.pack(">IIBBBBB", IMAGE_SIDE, IMAGE_SIDE, 8, 2, 0, 0, 0)
    body = chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(row * IMAGE_SIDE)) + chunk(b"IEND", b"")
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + body)


@pytest.mark.integration
def test_the_real_model_on_the_gpu_matches_each_color_to_its_text(tmp_path: Path) -> None:
    pytest.importorskip("torch")
    from argos.evaluation.adapters.siglip_scorer import SiglipScorer

    write_solid_png(tmp_path / "red.png", RED)
    write_solid_png(tmp_path / "blue.png", BLUE)
    scorer = SiglipScorer.load(REPOSITORY_ROOT / "data" / "models")

    red, blue = scorer.score([tmp_path / "red.png", tmp_path / "blue.png"], TEXTS)

    assert scorer.versions()["device"] == "cuda"
    assert red[0] > red[1]
    assert blue[1] > blue[0]
    assert all(0.0 <= score <= 1.0 for score in [*red, *blue])
