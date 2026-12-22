from collections.abc import Iterable, MutableSequence
from typing import TypeVar

_Value = TypeVar("_Value")

class RepeatedScalarFieldContainer(MutableSequence[_Value]): ...

class RepeatedCompositeFieldContainer(MutableSequence[_Value]):
    def add(self, **kwargs: object) -> _Value: ...
    def extend(self, values: Iterable[_Value]) -> None: ...
