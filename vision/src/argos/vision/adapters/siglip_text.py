from pathlib import Path
from typing import Self

import torch
from transformers import AutoModel, AutoProcessor, PreTrainedModel, ProcessorMixin

from argos.platform.models import require_model
from argos.vision.adapters.pinned_models import SIGLIP2_BASE_256
from argos.vision.adapters.siglip_observer import PRECISIONS, TEXT_LENGTH
from argos.vision.domain.records import Matrix, ModelVersion


class SiglipTextEncoder:
    def __init__(self, model: PreTrainedModel, processor: ProcessorMixin, device: str, precision: str) -> None:
        self._model = model
        self._processor = processor
        self._device = device
        self._precision = precision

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

    def encode(self, text: str) -> Matrix:
        inputs = self._processor(
            text=[text.lower()], padding="max_length", max_length=TEXT_LENGTH, truncation=True, return_tensors="pt"
        ).to(self._device)
        with torch.inference_mode():
            features = self._model.get_text_features(input_ids=inputs["input_ids"]).pooler_output.float()
            normalized = torch.nn.functional.normalize(features, dim=-1)
        vectors: Matrix = normalized.cpu().numpy()
        return vectors[0]
