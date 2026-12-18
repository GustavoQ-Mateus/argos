import json
import logging
import warnings
from pathlib import Path

import pytest
import structlog

from argos.platform.logs import bind_run_id, configure_logging


def captured_lines(capsys: pytest.CaptureFixture[str]) -> list[dict[str, object]]:
    lines = [line for line in capsys.readouterr().err.splitlines() if line.strip()]
    return [json.loads(line) for line in lines]


def test_event_is_one_json_line_with_level_timestamp_and_event(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")

    structlog.get_logger().info("something_happened", answer=42)

    [entry] = captured_lines(capsys)
    assert entry["event"] == "something_happened"
    assert entry["level"] == "info"
    assert entry["answer"] == 42
    assert "run_id" not in entry


def test_timestamp_is_iso_8601_in_utc(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")

    structlog.get_logger().info("tick")

    [entry] = captured_lines(capsys)
    assert str(entry["timestamp"]).endswith("Z")


def test_run_id_is_added_once_bound(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")
    bind_run_id("abc123")

    structlog.get_logger().info("tick")

    [entry] = captured_lines(capsys)
    assert entry["run_id"] == "abc123"


def test_level_below_the_configured_one_is_dropped(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("WARNING")

    structlog.get_logger().info("quiet")
    structlog.get_logger().warning("loud")

    assert [entry["event"] for entry in captured_lines(capsys)] == ["loud"]


def test_standard_library_records_come_out_as_json(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")

    logging.getLogger("some.library").warning("plain message")

    [entry] = captured_lines(capsys)
    assert entry["event"] == "plain message"
    assert entry["level"] == "warning"


def test_noisy_libraries_are_kept_at_warning(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("DEBUG")

    logging.getLogger("alembic.runtime.migration").info("Running upgrade")
    logging.getLogger("mlflow.store").info("created")

    assert captured_lines(capsys) == []


def test_python_warnings_come_out_as_json(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")

    warnings.warn("careful", UserWarning, stacklevel=1)

    entries = captured_lines(capsys)
    assert any("careful" in str(entry["event"]) for entry in entries)


def test_exception_is_summarized_without_traceback_or_message(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")

    try:
        raise ValueError("secret detail")
    except ValueError:
        structlog.get_logger().exception("failed")

    [entry] = captured_lines(capsys)
    assert entry["error_type"] == "ValueError"
    assert "secret detail" not in json.dumps(entry)
    assert "exception" not in entry


def test_home_directory_is_redacted(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")
    home = str(Path.home())

    structlog.get_logger().info("path", location=f"{home}/something")
    logging.getLogger("lib").warning("see %s", home)

    first, second = captured_lines(capsys)
    assert first["location"] == "~/something"
    assert home not in json.dumps(second)
