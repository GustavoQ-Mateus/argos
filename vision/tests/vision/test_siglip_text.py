import socket
from pathlib import Path

import numpy as np
import pytest

from argos.platform.config import REPOSITORY_ROOT
from argos.platform.downloads import IntegrityError

pytest.importorskip("transformers")

from argos.vision.adapters import siglip_text
from argos.vision.adapters.pinned_models import SIGLIP2_BASE_256
from argos.vision.adapters.siglip_text import SiglipTextEncoder

MODELS = REPOSITORY_ROOT / "data" / "models"
WEIGHTS = next(file.sha256 for file in SIGLIP2_BASE_256.files if file.name == "model.safetensors")
EMBEDDING_SIZE = 768
SAME_TEXT_AGREEMENT = 0.99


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


@pytest.fixture(scope="module")
def encoder() -> SiglipTextEncoder:
    return SiglipTextEncoder.load(MODELS, "fp16")


@pytest.mark.integration
def test_a_text_becomes_a_vector_of_length_one_in_the_space_of_the_crops(encoder: SiglipTextEncoder) -> None:
    vector = encoder.encode("a gray SUV with a box on the roof")

    assert vector.shape == (EMBEDDING_SIZE,)
    assert vector.dtype == np.float32
    assert np.linalg.norm(vector) == pytest.approx(1.0, abs=1e-3)


@pytest.mark.integration
def test_the_same_text_gives_the_same_vector_and_another_text_gives_another(encoder: SiglipTextEncoder) -> None:
    gray = encoder.encode("a gray SUV")

    assert float(gray @ encoder.encode("a gray SUV")) == pytest.approx(1.0, abs=1e-3)
    assert float(gray @ encoder.encode("a red truck")) < SAME_TEXT_AGREEMENT


@pytest.mark.integration
def test_capital_letters_do_not_change_the_vector(encoder: SiglipTextEncoder) -> None:
    assert float(encoder.encode("A Gray SUV") @ encoder.encode("a gray suv")) == pytest.approx(1.0, abs=1e-3)


@pytest.mark.integration
def test_the_version_names_the_pinned_weights_and_the_precision(encoder: SiglipTextEncoder) -> None:
    version = encoder.version

    assert (version.name, version.version, version.sha256, version.precision) == (
        SIGLIP2_BASE_256.name,
        SIGLIP2_BASE_256.version,
        WEIGHTS,
        "fp16",
    )


@pytest.mark.integration
def test_the_precision_changes_the_vector_very_little() -> None:
    half = SiglipTextEncoder.load(MODELS, "fp16").encode("a gray SUV")
    single = SiglipTextEncoder.load(MODELS, "fp32").encode("a gray SUV")

    assert float(half @ single) > SAME_TEXT_AGREEMENT


@pytest.mark.integration
def test_the_text_model_runs_with_the_network_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    attempts = block_network(monkeypatch)

    vector = SiglipTextEncoder.load(MODELS, "fp16").encode("a gray SUV")

    assert vector.shape == (EMBEDDING_SIZE,)
    assert attempts == []


def test_a_precision_that_does_not_exist_is_refused() -> None:
    with pytest.raises(ValueError, match="precision"):
        SiglipTextEncoder.load(MODELS, "int4")


@pytest.mark.integration
def test_a_model_with_a_file_of_another_hash_is_refused_before_it_is_opened(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / SIGLIP2_BASE_256.name / SIGLIP2_BASE_256.version
    folder.mkdir(parents=True)
    for file in SIGLIP2_BASE_256.files:
        (folder / file.name).write_bytes(b"not the pinned file")
    opened: list[object] = []

    def open_model(*arguments: object, **_: object) -> None:
        opened.append(arguments)

    monkeypatch.setattr(siglip_text.AutoModel, "from_pretrained", open_model)

    with pytest.raises(IntegrityError, match="pinned hash"):
        SiglipTextEncoder.load(tmp_path, "fp16")

    assert opened == []
