import pytest

from argos.platform.models import PinnedModel
from argos.vision.adapters.pinned_models import DETECTORS, PINNED_MODELS, SIGLIP2_BASE_256


def test_the_text_image_model_lists_the_weights_and_every_other_file() -> None:
    hashes = {file.name: file.sha256 for file in SIGLIP2_BASE_256.files}

    assert len(hashes) == 7
    assert hashes["model.safetensors"].startswith("6125cacc")
    assert all(SIGLIP2_BASE_256.version in file.url for file in SIGLIP2_BASE_256.files)


def test_the_three_detector_sizes_of_the_comparison_are_pinned() -> None:
    assert [model.name for model in DETECTORS] == ["rfdetr-nano", "rfdetr-small", "rfdetr-medium"]
    assert all(model.version == model.files[0].sha256[:8] for model in DETECTORS)


@pytest.mark.parametrize("model", PINNED_MODELS, ids=lambda model: model.name)
def test_every_pinned_file_has_a_full_hash_a_secure_address_and_an_open_license(model: PinnedModel) -> None:
    assert model.license == "Apache-2.0"
    assert all(len(file.sha256) == 64 and file.url.startswith("https://") for file in model.files)
