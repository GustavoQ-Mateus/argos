import subprocess
import sys
from pathlib import Path

VISION_ROOT = Path(__file__).resolve().parents[1]
CONTRACT_ROOT = VISION_ROOT.parent / "docs" / "contratos"
PROTO_FILE = "vision/v1/vision.proto"
OUTPUT_ROOT = VISION_ROOT / "src" / "argos" / "contract"
GENERATED_FILES = ("vision/v1/vision_pb2.py", "vision/v1/vision_pb2.pyi")


def generate(output_root: Path) -> None:
    output_root.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        "-m",
        "grpc_tools.protoc",
        f"--proto_path={CONTRACT_ROOT}",
        f"--python_out={output_root}",
        f"--pyi_out={output_root}",
        PROTO_FILE,
    ]
    subprocess.run(command, check=True)


if __name__ == "__main__":
    generate(OUTPUT_ROOT)
