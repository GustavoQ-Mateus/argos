from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

from torch import Tensor, dtype

__version__: str

class BatchFeature(Mapping[str, Tensor]):
    def __getitem__(self, key: str) -> Tensor: ...
    def __iter__(self) -> Iterator[str]: ...
    def __len__(self) -> int: ...
    def to(self, device: str) -> BatchFeature: ...

class ModelOutput:
    logits_per_image: Tensor

class FeaturesOutput:
    pooler_output: Tensor

class PreTrainedModel:
    logit_scale: Tensor
    logit_bias: Tensor
    def get_image_features(self, *, pixel_values: Tensor) -> FeaturesOutput: ...
    def get_text_features(self, *, input_ids: Tensor) -> FeaturesOutput: ...
    def to(self, device: str) -> PreTrainedModel: ...
    def eval(self) -> PreTrainedModel: ...
    def __call__(self, **inputs: object) -> ModelOutput: ...

class ProcessorMixin:
    def __call__(
        self,
        *,
        text: Sequence[str] | None = None,
        images: Sequence[object] | None = None,
        padding: str = "longest",
        max_length: int | None = None,
        truncation: bool = False,
        input_data_format: str | None = None,
        return_tensors: str,
    ) -> BatchFeature: ...

class AutoModel:
    @staticmethod
    def from_pretrained(
        path: Path, *, local_files_only: bool, use_safetensors: bool, dtype: dtype
    ) -> PreTrainedModel: ...

class AutoProcessor:
    @staticmethod
    def from_pretrained(path: Path, *, local_files_only: bool) -> ProcessorMixin: ...
