import logging
import sys
import warnings
from collections.abc import MutableMapping
from pathlib import Path
from typing import Any, cast

import structlog
from structlog.contextvars import bind_contextvars, clear_contextvars
from structlog.types import EventDict, Processor

QUIET_LIBRARIES = ("alembic", "mlflow", "sqlalchemy")
HOME_PLACEHOLDER = "~"


def redact_home(_logger: object, _method: str, event_dict: MutableMapping[str, Any]) -> MutableMapping[str, Any]:
    home = str(Path.home())
    variants = {home, Path.home().as_posix()}
    for key, value in event_dict.items():
        if isinstance(value, str):
            for variant in variants:
                value = value.replace(variant, HOME_PLACEHOLDER)
            event_dict[key] = value
    return event_dict


def summarize_exception(
    _logger: object, _method: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    exception: object = event_dict.pop("exc_info", None)
    if exception is True:
        exception = sys.exc_info()[1]
    if isinstance(exception, tuple):
        details = cast("tuple[object, ...]", exception)
        exception = details[1] if len(details) > 1 else None
    if isinstance(exception, BaseException):
        event_dict["error_type"] = type(exception).__name__
    return event_dict


def shared_processors() -> list[Processor]:
    return [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True, key="timestamp"),
        summarize_exception,
        redact_home,
    ]


def configure_logging(level: str) -> None:
    numeric_level = logging.getLevelNamesMapping()[level]
    processors = shared_processors()
    structlog.configure(
        processors=[*processors, structlog.processors.JSONRenderer()],
        wrapper_class=structlog.make_filtering_bound_logger(numeric_level),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
        cache_logger_on_first_use=False,
    )
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=[structlog.stdlib.ExtraAdder(), *processors],
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                structlog.processors.JSONRenderer(),
            ],
        )
    )
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(numeric_level)
    for name in QUIET_LIBRARIES:
        logging.getLogger(name).setLevel(max(numeric_level, logging.WARNING))
    warnings.simplefilter("default")
    logging.captureWarnings(True)


def bind_run_id(run_id: str) -> None:
    bind_contextvars(run_id=run_id)


def reset_logging() -> None:
    clear_contextvars()
    structlog.reset_defaults()
    logging.getLogger().handlers = []
    logging.captureWarnings(False)


EventMapping = EventDict
