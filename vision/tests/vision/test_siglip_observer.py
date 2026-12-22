from typing import Any, cast

import numpy as np
import pytest

from argos.vision.domain.features import Feature

torch = pytest.importorskip("torch")
pytest.importorskip("transformers")

from argos.vision.adapters.siglip_observer import PHRASES, SiglipObserver, prepare_text  # noqa: E402

DIMENSION = 4
SEED = 7
CUSTOM = {
    Feature.BODY_STYLE: tuple(f"Shape {number}" for number in range(5)),
    Feature.COLOR: tuple(f"COLOUR {number}" for number in range(10)),
    Feature.CARGO: ("With A Box", "Without"),
}


class FakeBatch(dict[str, Any]):
    def to(self, _: object) -> "FakeBatch":
        return self


class FakeOutput:
    def __init__(self, pooler_output: Any) -> None:
        self.pooler_output = pooler_output


class FakeProcessor:
    def __init__(self) -> None:
        self.texts: list[list[str]] = []

    def __call__(self, text: list[str] | None = None, images: list[Any] | None = None, **_: object) -> FakeBatch:
        if text is not None:
            self.texts.append(list(text))
            return FakeBatch(input_ids=torch.zeros(len(text), 2))
        return FakeBatch(pixel_values=torch.ones(len(images or []), 3))


class FakeModel:
    def __init__(self) -> None:
        self.logit_scale = torch.tensor(1.0)
        self.logit_bias = torch.tensor(0.0)
        self._generator = torch.Generator().manual_seed(SEED)

    def get_text_features(self, input_ids: Any) -> FakeOutput:
        return FakeOutput(torch.rand(len(input_ids), DIMENSION, generator=self._generator))

    def get_image_features(self, pixel_values: Any) -> FakeOutput:
        return FakeOutput(torch.rand(len(pixel_values), DIMENSION, generator=self._generator))


def observer_with(processor: FakeProcessor, model: FakeModel | None = None) -> SiglipObserver:
    return SiglipObserver(cast(Any, model or FakeModel()), cast(Any, processor), "cpu", "fp32")


def test_the_text_is_prepared_in_lower_case() -> None:
    assert prepare_text("A Photo Of An SUV") == "a photo of an suv"


def test_every_phrase_is_lowercased_before_it_is_encoded() -> None:
    processor = FakeProcessor()

    observer_with(processor)

    sent = processor.texts[0]
    assert sent == [phrase.lower() for group in PHRASES.values() for phrase in group]
    assert "a photo of an suv" in sent
    assert all(text == text.lower() for text in sent)


def test_other_phrases_are_lowercased_and_encoded_on_the_same_model() -> None:
    processor = FakeProcessor()
    observer = observer_with(processor)

    other = observer.with_phrases(CUSTOM)

    assert processor.texts[1] == [phrase.lower() for group in CUSTOM.values() for phrase in group]
    assert isinstance(other, SiglipObserver)


def test_the_same_embedding_always_gives_the_same_probabilities_that_sum_to_one() -> None:
    crops = [np.zeros((8, 8, 3), dtype=np.uint8), np.ones((8, 8, 3), dtype=np.uint8)]
    observer = observer_with(FakeProcessor())
    embeddings = observer.embed(crops)
    first = observer.readings_of(embeddings)
    second = observer.readings_of(embeddings)

    assert embeddings.shape == (2, DIMENSION)
    assert np.allclose(np.linalg.norm(embeddings, axis=1), 1.0, atol=1e-5)
    assert first.embeddings is embeddings
    for feature in PHRASES:
        assert np.array_equal(first.probabilities[feature], second.probabilities[feature])
        assert np.allclose(first.probabilities[feature].sum(axis=1), 1.0, atol=1e-5)


def test_the_groups_of_other_phrases_have_the_size_of_their_phrases() -> None:
    observer = observer_with(FakeProcessor()).with_phrases(CUSTOM)
    embeddings = observer.embed([np.zeros((8, 8, 3), dtype=np.uint8)])

    readings = observer.readings_of(embeddings)

    assert {feature: values.shape[1] for feature, values in readings.probabilities.items()} == {
        Feature.BODY_STYLE: 5,
        Feature.COLOR: 10,
        Feature.CARGO: 2,
    }
