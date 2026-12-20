from types import TracebackType

from torch import cuda as cuda

__version__: str

class dtype: ...  # noqa: N801

float32: dtype

class Tensor:
    def cpu(self) -> Tensor: ...
    def tolist(self) -> list[list[float]]: ...

class inference_mode:  # noqa: N801
    def __enter__(self) -> None: ...
    def __exit__(
        self, kind: type[BaseException] | None, value: BaseException | None, traceback: TracebackType | None
    ) -> None: ...

def sigmoid(input: Tensor) -> Tensor: ...
