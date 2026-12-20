import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, DotEnvSettingsSource, SettingsConfigDict

ENV_PREFIX = "ARGOS_"
ENV_FILE_NAME = ".env"
REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_DATA_DIR = Path("data")
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")
AWS_ACCOUNT_ID_PATTERN = re.compile(r"[0-9]{12}")
INVALID_VALUE_REASONS = {
    "log_level": f"expected one of {', '.join(LOG_LEVELS)}",
    "aws_account_id": "expected the 12 digits of the AWS account",
}
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]


@dataclass(frozen=True, slots=True)
class ConfigurationProblem:
    variable: str
    reason: str


class ConfigurationError(Exception):
    def __init__(self, problems: tuple[ConfigurationProblem, ...]) -> None:
        self.problems = problems
        super().__init__("; ".join(f"{problem.variable}: {problem.reason}" for problem in problems))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix=ENV_PREFIX, extra="ignore", frozen=True)

    data_dir: Path = DEFAULT_DATA_DIR
    log_level: LogLevel = "INFO"
    aws_account_id: SecretStr | None = None

    @field_validator("data_dir", mode="before")
    @classmethod
    def data_dir_must_not_be_blank(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            raise ValueError("data_dir must not be blank")
        return value

    @field_validator("aws_account_id", mode="before")
    @classmethod
    def aws_account_id_must_be_blank_or_twelve_digits(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        if not value.strip():
            return None
        if not AWS_ACCOUNT_ID_PATTERN.fullmatch(value.strip()):
            raise ValueError("aws_account_id must have 12 digits")
        return value.strip()


def known_variables() -> set[str]:
    return {ENV_PREFIX + name.upper() for name in Settings.model_fields}


def unknown_variables(root: Path) -> list[ConfigurationProblem]:
    known = known_variables()
    env_file = DotEnvSettingsSource(Settings, env_file=root / ENV_FILE_NAME, env_file_encoding="utf-8")
    names = {name.upper() for name in [*os.environ, *env_file.env_vars]}
    return [
        ConfigurationProblem(name, "unknown variable")
        for name in sorted(names)
        if name.startswith(ENV_PREFIX) and name not in known
    ]


def problems_from_validation(error: ValidationError) -> list[ConfigurationProblem]:
    problems: list[ConfigurationProblem] = []
    for detail in error.errors():
        name = str(detail["loc"][0]) if detail["loc"] else ""
        reason = INVALID_VALUE_REASONS.get(name, "invalid value")
        problems.append(ConfigurationProblem(ENV_PREFIX + name.upper(), reason))
    return problems


def nearest_existing_directory(path: Path) -> Path | None:
    for candidate in [path, *path.parents]:
        if candidate.exists():
            return candidate if candidate.is_dir() else None
    return None


def data_dir_problem(data_dir: Path) -> ConfigurationProblem | None:
    existing = nearest_existing_directory(data_dir)
    if existing is None:
        return ConfigurationProblem(ENV_PREFIX + "DATA_DIR", "must be a directory or a path that can be created")
    if not os.access(existing, os.W_OK):
        return ConfigurationProblem(ENV_PREFIX + "DATA_DIR", "is not writable")
    return None


def load_settings(root: Path = REPOSITORY_ROOT) -> Settings:
    problems: list[ConfigurationProblem] = []
    settings: Settings | None = None
    try:
        problems = unknown_variables(root)
        settings = Settings(_env_file=root / ENV_FILE_NAME, _env_file_encoding="utf-8")  # pyright: ignore[reportCallIssue]
    except ValidationError as error:
        problems.extend(problems_from_validation(error))
    except (UnicodeDecodeError, OSError) as error:
        problem = ConfigurationProblem(ENV_FILE_NAME, "cannot be read as UTF-8 text")
        raise ConfigurationError((problem,)) from error
    if settings is not None:
        data_dir = settings.data_dir if settings.data_dir.is_absolute() else root / settings.data_dir
        settings = settings.model_copy(update={"data_dir": data_dir})
        problem = data_dir_problem(data_dir)
        if problem is not None:
            problems.append(problem)
    if problems or settings is None:
        unique = {problem.variable: problem for problem in problems}
        raise ConfigurationError(tuple(unique.values()))
    return settings
