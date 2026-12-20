from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

from torch import Tensor, dtype

__version__: str

class BatchFeature(Mapping[str, object]):
    def __getitem__(self, key: str) -> object: ...
    def __iter__(self) -> Iterator[str]: ...
    def __len__(self) -> int: ...
    def to(self, device: str) -> BatchFeature: ...

class ModelOutput:
    logits_per_image: Tensor

class PreTrainedModel:
    def to(self, device: str) -> PreTrainedModel: ...
    def eval(self) -> PreTrainedModel: ...
    def __call__(self, **inputs: object) -> ModelOutput: ...

class ProcessorMixin:
    def __call__(
        self,
        *,
        text: Sequence[str],
        images: Sequence[object],
        padding: str,
        max_length: int,
        truncation: bool,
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
