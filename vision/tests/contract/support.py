import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

CONTRACT_ROOT = Path(__file__).resolve().parents[3] / "docs" / "contratos"
EXAMPLE_ROOT = CONTRACT_ROOT / "exemplos"


def read_json(file: Path) -> dict[str, Any]:
    return json.loads(file.read_text(encoding="utf-8"))


def schema(name: str) -> dict[str, Any]:
    return read_json(CONTRACT_ROOT / f"{name}.schema.json")


def contract_errors(name: str, content: dict[str, Any]) -> list[str]:
    definition = schema(name)
    Draft202012Validator.check_schema(definition)  # pyright: ignore[reportUnknownMemberType]
    validator = Draft202012Validator(definition)
    return [error.message for error in validator.iter_errors(content)]  # pyright: ignore[reportUnknownMemberType]
