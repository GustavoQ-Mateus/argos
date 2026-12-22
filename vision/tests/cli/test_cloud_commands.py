from pathlib import Path

import pytest
from tests.platform.cloud.support import ACCOUNT, USER_ARN, FakeCloud
from typer.testing import CliRunner

from argos.cli import cloud_commands
from argos.cli.main import app

runner = CliRunner()


@pytest.fixture
def cloud(project: Path, monkeypatch: pytest.MonkeyPatch) -> FakeCloud:
    fake = FakeCloud()
    for name, content in {"vision/pyproject.toml": b"", "vision/uv.lock": b""}.items():
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_bytes(content)
    monkeypatch.setenv("ARGOS_AWS_ACCOUNT_ID", ACCOUNT)
    monkeypatch.setattr(cloud_commands, "RUNNER", fake)
    monkeypatch.setattr(cloud_commands, "PROJECT_ROOT", project)
    monkeypatch.setattr(cloud_commands, "MANIFEST_PATH", project / "data-manifest.json")
    return fake


def test_estimate_shows_hourly_and_session_cost_with_source_and_date(cloud: FakeCloud) -> None:
    result = runner.invoke(app, ["cloud", "estimate"])

    assert result.exit_code == 0, result.output
    assert "US$ 1.00 per hour" in result.output
    assert "US$ 5.99" in result.output
    assert "2026-12-19" in result.output
    assert "https://aws.amazon.com/ec2/pricing/on-demand/" in result.output
    assert cloud.calls == []


def test_up_shows_the_masked_account_and_stops_without_confirmation(cloud: FakeCloud) -> None:
    result = runner.invoke(app, ["cloud", "up"], input="n\n")

    assert result.exit_code == 1
    assert "********1234" in result.output
    assert "us-east-1" in result.output
    assert "US$" in result.output
    assert ACCOUNT not in result.output
    assert cloud.terraform_commands() == []


def test_up_has_no_option_to_skip_the_confirmation(cloud: FakeCloud) -> None:
    result = runner.invoke(app, ["cloud", "up", "--yes"])

    assert result.exit_code != 0
    assert cloud.calls == []


def test_up_with_a_long_lived_credential_says_how_to_assume_the_role(cloud: FakeCloud) -> None:
    cloud.arn = USER_ARN

    result = runner.invoke(app, ["cloud", "up"], input="y\n")

    assert result.exit_code == 1
    assert "argos-operator" in result.stderr
    assert ACCOUNT not in result.output + result.stderr


def test_leftovers_without_the_account_variable_says_which_one_to_set(
    cloud: FakeCloud, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ARGOS_AWS_ACCOUNT_ID")

    result = runner.invoke(app, ["cloud", "leftovers"])

    assert result.exit_code == 1
    assert "ARGOS_AWS_ACCOUNT_ID" in result.stderr
    assert cloud.calls == []


def test_leftovers_fails_when_something_unexpected_exists(cloud: FakeCloud) -> None:
    cloud.add_session()

    result = runner.invoke(app, ["cloud", "leftovers"])

    assert result.exit_code == 1
    assert "leftover" in result.output
    assert ACCOUNT not in result.output


def test_leftovers_succeeds_with_only_the_permanent_base(cloud: FakeCloud) -> None:
    result = runner.invoke(app, ["cloud", "leftovers"])

    assert result.exit_code == 0, result.output
    assert "permanent" in result.output
