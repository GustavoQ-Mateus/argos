import hashlib
import json
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SCHEMA_VERSION = "1.0.0"
PATH_PATTERN = r"^(?!.*(^|/)\.{1,2}(/|$))[^/\\:*?\"<>|]+(/[^/\\:*?\"<>|]+)*$"
SHA256_PATTERN = r"^[0-9a-f]{64}$"
NON_BLANK_PATTERN = r"\S"
UTC_DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$"
URL_PATTERN = r"^https?://\S+$"

Usage = Literal["training", "validation", "evaluation", "showcase"]
NonBlank = Annotated[str, Field(pattern=NON_BLANK_PATTERN)]
STRICT = ConfigDict(extra="forbid", frozen=True, regex_engine="python-re")


class ManifestFile(BaseModel):
    model_config = STRICT

    path: Annotated[str, Field(pattern=PATH_PATTERN)]
    sha256: Annotated[str, Field(pattern=SHA256_PATTERN)]
    origin: NonBlank
    license: NonBlank
    recorded_at: Annotated[str, Field(pattern=UTC_DATE_PATTERN)]
    source_url: Annotated[str, Field(pattern=URL_PATTERN)] | None = None
    scenario: NonBlank | None = None
    seed: Annotated[int, Field(ge=0, strict=True)] | None = None
    usage: Usage | None = None

    @field_validator("recorded_at")
    @classmethod
    def must_be_a_real_date(cls, value: str) -> str:
        datetime.fromisoformat(value)
        return value

    @model_validator(mode="after")
    def scenario_seed_and_usage_go_together(self) -> Self:
        if (self.scenario is None) != (self.seed is None):
            raise ValueError("scenario and seed must be given together")
        if self.usage is not None and self.scenario is None:
            raise ValueError("usage is only accepted with a scenario")
        return self


class Manifest(BaseModel):
    model_config = STRICT

    schema_version: Literal["1.0.0"]
    files: tuple[ManifestFile, ...]

    @classmethod
    def empty(cls) -> Self:
        return cls(schema_version=SCHEMA_VERSION, files=())

    @model_validator(mode="after")
    def paths_are_unique(self) -> Self:
        paths = [file.path for file in self.files]
        if len(paths) != len(set(paths)):
            raise ValueError("duplicate path in manifest")
        return self

    def sorted_document(self) -> dict[str, object]:
        document = self.model_dump(mode="json", exclude_none=True)
        document["files"] = sorted(document["files"], key=lambda file: file["path"])
        return document

    def canonical_bytes(self) -> bytes:
        text = json.dumps(self.sorted_document(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return text.encode("utf-8")

    def content_hash(self) -> str:
        return hashlib.sha256(self.canonical_bytes()).hexdigest()
