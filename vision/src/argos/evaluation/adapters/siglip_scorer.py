import platform
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Self

import torch
import transformers
from transformers import AutoModel, AutoProcessor
from transformers.image_utils import load_image

from argos.evaluation.adapters.model_files import SIGLIP2_BASE_256, fetch_model

TEXT_LENGTH = 64
BATCH_SIZE = 16


class SiglipScorer:
    def __init__(
        self, model: transformers.PreTrainedModel, processor: transformers.ProcessorMixin, device: str
    ) -> None:
        self._model = model
        self._processor = processor
        self._device = device

    @classmethod
    def load(cls, models_dir: Path) -> Self:
        folder = fetch_model(SIGLIP2_BASE_256, models_dir)
        device = "cuda" if torch.cuda.is_available() else "cpu"
        processor = AutoProcessor.from_pretrained(folder, local_files_only=True)
        model = AutoModel.from_pretrained(folder, local_files_only=True, use_safetensors=True, dtype=torch.float32)
        return cls(model.to(device).eval(), processor, device)

    def versions(self) -> Mapping[str, str]:
        return {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "transformers": transformers.__version__,
            "device": self._device,
            "gpu": torch.cuda.get_device_name() if self._device == "cuda" else "none",
            "model": SIGLIP2_BASE_256.repository,
            "model_revision": SIGLIP2_BASE_256.revision,
            "weights_sha256": SIGLIP2_BASE_256.hashes["model.safetensors"],
        }

    def score(self, images: Sequence[Path], texts: Sequence[str]) -> Sequence[Sequence[float]]:
        scores: list[list[float]] = []
        for start in range(0, len(images), BATCH_SIZE):
            inputs = self._processor(
                text=list(texts),
                images=[load_image(str(image)) for image in images[start : start + BATCH_SIZE]],
                padding="max_length",
                max_length=TEXT_LENGTH,
                truncation=True,
                return_tensors="pt",
            ).to(self._device)
            with torch.inference_mode():
                logits = self._model(**inputs).logits_per_image
            scores += torch.sigmoid(logits).cpu().tolist()
        return scores
