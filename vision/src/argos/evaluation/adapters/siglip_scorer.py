import platform
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Self

import torch
import transformers
from transformers import AutoModel, AutoProcessor
from transformers.image_utils import load_image

from argos.platform.models import require_model
from argos.vision.adapters.pinned_models import SIGLIP2_BASE_256

if TYPE_CHECKING:
    from transformers.image_utils import LoadedImage

TEXT_LENGTH = 64
BATCH_SIZE = 16


def scaled(image: "LoadedImage", factor: float) -> "LoadedImage":
    if factor >= 1.0:
        return image
    width, height = image.size
    return image.resize((max(1, round(width * factor)), max(1, round(height * factor))))


class SiglipScorer:
    def __init__(
        self, model: transformers.PreTrainedModel, processor: transformers.ProcessorMixin, device: str
    ) -> None:
        self._model = model
        self._processor = processor
        self._device = device

    @classmethod
    def load(cls, models_dir: Path) -> Self:
        folder = require_model(SIGLIP2_BASE_256, models_dir)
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
            "model": SIGLIP2_BASE_256.name,
            "model_revision": SIGLIP2_BASE_256.version,
            "weights_sha256": next(file.sha256 for file in SIGLIP2_BASE_256.files if file.name == "model.safetensors"),
        }

    def score(
        self, images: Sequence[Path], texts: Sequence[str], scales: Sequence[float] | None = None
    ) -> Sequence[Sequence[float]]:
        factors = scales if scales is not None else [1.0] * len(images)
        scores: list[list[float]] = []
        for start in range(0, len(images), BATCH_SIZE):
            batch = zip(images[start : start + BATCH_SIZE], factors[start : start + BATCH_SIZE], strict=True)
            inputs = self._processor(
                text=list(texts),
                images=[scaled(load_image(str(image)), factor) for image, factor in batch],
                padding="max_length",
                max_length=TEXT_LENGTH,
                truncation=True,
                return_tensors="pt",
            ).to(self._device)
            with torch.inference_mode():
                logits = self._model(**inputs).logits_per_image
            scores += torch.sigmoid(logits).cpu().tolist()
        return scores
