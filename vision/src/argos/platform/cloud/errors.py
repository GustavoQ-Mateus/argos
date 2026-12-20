from argos.platform.cloud.redaction import redact


class CloudError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = redact(message)
        super().__init__(f"{code}: {self.message}")
