class EnumTypeWrapper(type):
    def keys(cls) -> list[str]: ...
    def Name(cls, number: int) -> str: ...  # noqa: N802
    def Value(cls, name: str) -> int: ...  # noqa: N802
