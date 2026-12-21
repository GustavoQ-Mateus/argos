from pathlib import Path

from tools.generate_contract import GENERATED_FILES, OUTPUT_ROOT, generate


def normalized(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def test_generated_types_are_the_ones_the_proto_file_produces(tmp_path: Path) -> None:
    generate(tmp_path)

    for name in GENERATED_FILES:
        assert normalized(OUTPUT_ROOT / name) == normalized(tmp_path / name), (
            f"{name} is out of date, run: uv run python tools/generate_contract.py"
        )
