from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Self

import numpy as np
import numpy.typing as npt
import torch
from transformers import AutoModel, AutoProcessor, PreTrainedModel, ProcessorMixin

from argos.platform.models import require_model
from argos.vision.adapters.pinned_models import SIGLIP2_BASE_256
from argos.vision.domain.features import BodyStyle, Color, Feature, FeatureValue
from argos.vision.domain.observation import OBSERVED_GROUPS
from argos.vision.domain.ports import CropReadings
from argos.vision.domain.records import ModelVersion
from argos.vision.domain.video import Frame

TEXT_LENGTH = 64
PRECISIONS = {"fp32": torch.float32, "fp16": torch.float16}
BODY_STYLE_PHRASES = {
    BodyStyle.SUV: "a photo of an SUV",
    BodyStyle.HATCHBACK: "a photo of a hatchback car",
    BodyStyle.SEDAN: "a photo of a sedan car",
    BodyStyle.COUPE: "a photo of a coupe car",
    BodyStyle.WAGON: "a photo of a station wagon",
}
CARGO_PHRASES = {True: "a car with a box on the roof", False: "a car with an empty roof"}

Matrix = npt.NDArray[np.float32]


def phrase_of(feature: Feature, value: FeatureValue) -> str:
    if feature == Feature.BODY_STYLE:
        return BODY_STYLE_PHRASES[BodyStyle(str(value))]
    if feature == Feature.COLOR:
        return f"a photo of a {Color(str(value)).value} car"
    return CARGO_PHRASES[bool(value)]


PHRASES: Mapping[Feature, tuple[str, ...]] = {
    feature: tuple(phrase_of(feature, value) for value in values) for feature, values in OBSERVED_GROUPS.items()
}


def prepare_text(text: str) -> str:
    return text.lower()


def group_slices(phrases_by_feature: Mapping[Feature, tuple[str, ...]] = PHRASES) -> Mapping[Feature, slice]:
    slices: dict[Feature, slice] = {}
    start = 0
    for feature, phrases in phrases_by_feature.items():
        slices[feature] = slice(start, start + len(phrases))
        start += len(phrases)
    return slices


def softmax(logits: Matrix) -> Matrix:
    shifted = np.exp(logits - logits.max(axis=1, keepdims=True))
    return (shifted / shifted.sum(axis=1, keepdims=True)).astype(np.float32)


class SiglipObserver:
    def __init__(
        self,
        model: PreTrainedModel,
        processor: ProcessorMixin,
        device: str,
        precision: str,
        phrases: Mapping[Feature, tuple[str, ...]] = PHRASES,
    ) -> None:
        self._model = model
        self._processor = processor
        self._device = device
        self._precision = precision
        self._phrases = phrases
        self._slices = group_slices(phrases)
        self._text = self._encode_phrases()

    @classmethod
    def load(cls, models_dir: Path, precision: str) -> Self:
        if precision not in PRECISIONS:
            raise ValueError(f"the precision must be one of {', '.join(PRECISIONS)}")
        folder = require_model(SIGLIP2_BASE_256, models_dir)
        device = "cuda" if torch.cuda.is_available() else "cpu"
        processor = AutoProcessor.from_pretrained(folder, local_files_only=True)
        model = AutoModel.from_pretrained(
            folder, local_files_only=True, use_safetensors=True, dtype=PRECISIONS[precision]
        )
        return cls(model.to(device).eval(), processor, device, precision)

    @property
    def version(self) -> ModelVersion:
        weights = next(file.sha256 for file in SIGLIP2_BASE_256.files if file.name == "model.safetensors")
        return ModelVersion(SIGLIP2_BASE_256.name, SIGLIP2_BASE_256.version, weights, self._precision)

    def with_phrases(self, phrases: Mapping[Feature, tuple[str, ...]]) -> Self:
        return type(self)(self._model, self._processor, self._device, self._precision, phrases)

    def embed(self, crops: Sequence[Frame]) -> Matrix:
        inputs = self._processor(images=list(crops), input_data_format="channels_last", return_tensors="pt").to(
            self._device
        )
        with torch.inference_mode():
            pixels = inputs["pixel_values"].to(PRECISIONS[self._precision])
            features = self._model.get_image_features(pixel_values=pixels).pooler_output.float()
            return torch.nn.functional.normalize(features, dim=-1).cpu().numpy()

    def readings_of(self, embeddings: Matrix) -> CropReadings:
        with torch.inference_mode():
            vectors = torch.from_numpy(embeddings).to(self._device)
            logits = vectors @ self._text.t() * self._model.logit_scale.exp() + self._model.logit_bias
        scores = logits.cpu().numpy()
        probabilities = {feature: softmax(scores[:, part]) for feature, part in self._slices.items()}
        return CropReadings(probabilities, embeddings)

    def observe(self, crops: Sequence[Frame]) -> CropReadings:
        return self.readings_of(self.embed(crops))

    def _encode_phrases(self) -> torch.Tensor:
        phrases = [prepare_text(phrase) for group in self._phrases.values() for phrase in group]
        inputs = self._processor(
            text=phrases, padding="max_length", max_length=TEXT_LENGTH, truncation=True, return_tensors="pt"
        ).to(self._device)
        with torch.inference_mode():
            features = self._model.get_text_features(input_ids=inputs["input_ids"]).pooler_output.float()
            return torch.nn.functional.normalize(features, dim=-1)
