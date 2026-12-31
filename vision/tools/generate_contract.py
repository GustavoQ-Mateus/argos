import subprocess
import sys
from pathlib import Path

VISION_ROOT = Path(__file__).resolve().parents[1]
CONTRACT_ROOT = VISION_ROOT.parent / "docs" / "contratos"
PROTO_FILE = "vision/v1/vision.proto"
OUTPUT_ROOT = VISION_ROOT / "src" / "argos" / "contract"
SERVICE_FILE = "vision/v1/vision_pb2_grpc.py"
GENERATED_FILES = ("vision/v1/vision_pb2.py", "vision/v1/vision_pb2.pyi", SERVICE_FILE)
PROTOC_IMPORT = "from vision.v1 import "
PROJECT_IMPORT = "from argos.contract.vision.v1 import "


class ContractImportError(RuntimeError):
    pass


def generate(output_root: Path) -> None:
    output_root.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        "-m",
        "grpc_tools.protoc",
        f"--proto_path={CONTRACT_ROOT}",
        f"--python_out={output_root}",
        f"--pyi_out={output_root}",
        f"--grpc_python_out={output_root}",
        PROTO_FILE,
    ]
    subprocess.run(command, check=True)
    point_to_the_project_package(output_root / SERVICE_FILE)


def point_to_the_project_package(service_file: Path) -> None:
    source = service_file.read_text(encoding="utf-8")
    occurrences = source.count(PROTOC_IMPORT)
    if occurrences != 1:
        raise ContractImportError(f"expected one '{PROTOC_IMPORT}' in {service_file.name}, found {occurrences}")
    service_file.write_text(source.replace(PROTOC_IMPORT, PROJECT_IMPORT), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    generate(OUTPUT_ROOT)
