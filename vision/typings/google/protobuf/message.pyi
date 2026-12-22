class Message:
    def CopyFrom(self, other_msg: Message) -> None: ...  # noqa: N802
    def HasField(self, field_name: str) -> bool: ...  # noqa: N802
    def SerializeToString(self) -> bytes: ...  # noqa: N802
    def WhichOneof(self, oneof_group: str) -> str | None: ...  # noqa: N802
