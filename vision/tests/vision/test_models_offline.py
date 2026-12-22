import shutil
import socket
from pathlib import Path

import numpy as np
import pytest

from argos.platform.config import REPOSITORY_ROOT
from argos.platform.downloads import IntegrityError

pytest.importorskip("rfdetr")
pytest.importorskip("transformers")

from argos.vision.adapters import rfdetr_detector, siglip_observer
from argos.vision.adapters.pinned_models import DETECTORS, SIGLIP2_BASE_256
from argos.vision.adapters.rfdetr_detector import RfdetrDetector
from argos.vision.adapters.siglip_observer import SiglipObserver

MODELS = REPOSITORY_ROOT / "data" / "models"
MEDIUM = next(model for model in DETECTORS if model.name == "rfdetr-medium")


def block_network(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    attempts: list[str] = []

    def refuse(*arguments: object, **_: object) -> None:
        attempts.append(str(arguments))
        raise OSError("the network is blocked in this test")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    return attempts


@pytest.mark.integration
def test_the_models_load_and_run_with_the_network_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    attempts = block_network(monkeypatch)
    frame = np.zeros((360, 640, 3), dtype=np.uint8)

    detector = RfdetrDetector.load(MODELS, "medium", "fp16", 0.5)
    observer = SiglipObserver.load(MODELS, "fp16")
    detections = detector.detect([frame, frame])
    readings = observer.observe([frame])

    assert len(detections) == 2
    assert readings.embeddings.shape == (1, 768)
    assert attempts == []


@pytest.mark.integration
def test_a_detector_with_another_hash_is_refused_before_it_is_opened(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / MEDIUM.name / MEDIUM.version
    folder.mkdir(parents=True)
    (folder / MEDIUM.files[0].name).write_bytes(b"not the pinned weights")
    opened: list[str] = []

    def open_model(**arguments: object) -> None:
        opened.append(str(arguments))

    monkeypatch.setattr(rfdetr_detector, "MODEL_CLASSES", {"medium": open_model})

    with pytest.raises(IntegrityError, match="pinned hash"):
        RfdetrDetector.load(tmp_path, "medium", "fp16", 0.5)

    assert opened == []


@pytest.mark.integration
def test_a_text_image_model_with_a_file_of_another_hash_is_refused_before_it_is_opened(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / SIGLIP2_BASE_256.name / SIGLIP2_BASE_256.version
    folder.mkdir(parents=True)
    for file in SIGLIP2_BASE_256.files:
        (folder / file.name).write_bytes(b"not the pinned file")
    opened: list[object] = []

    def open_model(*arguments: object, **_: object) -> None:
        opened.append(arguments)

    monkeypatch.setattr(siglip_observer.AutoModel, "from_pretrained", open_model)

    with pytest.raises(IntegrityError, match="pinned hash"):
        SiglipObserver.load(tmp_path, "fp16")

    assert opened == []


@pytest.mark.integration
def test_a_real_weight_with_one_changed_byte_is_refused(tmp_path: Path) -> None:
    source = MODELS / MEDIUM.name / MEDIUM.version / MEDIUM.files[0].name
    folder = tmp_path / MEDIUM.name / MEDIUM.version
    folder.mkdir(parents=True)
    copy = folder / source.name
    shutil.copyfile(source, copy)
    with copy.open("r+b") as file:
        file.seek(1024)
        original = file.read(1)
        file.seek(1024)
        file.write(bytes([original[0] ^ 1]))

    with pytest.raises(IntegrityError, match="pinned hash"):
        RfdetrDetector.load(tmp_path, "medium", "fp16", 0.5)
