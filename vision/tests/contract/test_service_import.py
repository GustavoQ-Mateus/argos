from pathlib import Path

import pytest
from tools.generate_contract import ContractImportError, point_to_the_project_package

PROTOC_IMPORT = "from vision.v1 import vision_pb2 as vision_dot_v1_dot_vision__pb2\n"
PROJECT_IMPORT = "from argos.contract.vision.v1 import vision_pb2 as vision_dot_v1_dot_vision__pb2\n"


def service_file_with(directory: Path, source: str) -> Path:
    service_file = directory / "vision_pb2_grpc.py"
    service_file.write_text(source, encoding="utf-8", newline="\n")
    return service_file


def test_the_import_of_the_service_file_is_pointed_to_the_project_package(tmp_path: Path) -> None:
    service_file = service_file_with(tmp_path, f"import grpc\n{PROTOC_IMPORT}")

    point_to_the_project_package(service_file)

    assert service_file.read_bytes() == f"import grpc\n{PROJECT_IMPORT}".encode()


@pytest.mark.parametrize("source", ["import grpc\n", PROTOC_IMPORT + PROTOC_IMPORT], ids=["missing", "twice"])
def test_a_service_file_without_exactly_one_contract_import_is_refused(tmp_path: Path, source: str) -> None:
    service_file = service_file_with(tmp_path, source)

    with pytest.raises(ContractImportError):
        point_to_the_project_package(service_file)
