from pathlib import Path

import pytest

from argos.platform.config import REPOSITORY_ROOT, ConfigurationError, load_settings

SECRET_VALUE = "value-that-must-never-leak"


def write_env_file(root: Path, content: str) -> None:
    (root / ".env").write_text(content, encoding="utf-8")


def test_defaults_apply_without_env_file(tmp_path: Path) -> None:
    settings = load_settings(root=tmp_path)

    assert settings.data_dir == tmp_path / "data"
    assert settings.log_level == "INFO"


def test_repository_root_is_found_from_the_package_not_from_the_working_directory() -> None:
    assert (REPOSITORY_ROOT / "AGENTS.md").is_file()
    assert (REPOSITORY_ROOT / "vision" / "pyproject.toml").is_file()


def test_relative_data_dir_starts_at_the_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARGOS_DATA_DIR", "storage/runs-data")

    settings = load_settings(root=tmp_path)

    assert settings.data_dir == tmp_path / "storage" / "runs-data"


def test_absolute_data_dir_is_kept(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "elsewhere"
    target.mkdir()
    monkeypatch.setenv("ARGOS_DATA_DIR", str(target))

    settings = load_settings(root=tmp_path / "root")

    assert settings.data_dir == target


def test_env_file_in_the_root_is_read(tmp_path: Path) -> None:
    write_env_file(tmp_path, "ARGOS_LOG_LEVEL=DEBUG\n")

    settings = load_settings(root=tmp_path)

    assert settings.log_level == "DEBUG"


def test_environment_overrides_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_env_file(tmp_path, "ARGOS_LOG_LEVEL=DEBUG\n")
    monkeypatch.setenv("ARGOS_LOG_LEVEL", "ERROR")

    settings = load_settings(root=tmp_path)

    assert settings.log_level == "ERROR"


def test_invalid_log_level_from_environment_is_refused_by_name_without_the_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ARGOS_LOG_LEVEL", SECRET_VALUE)

    with pytest.raises(ConfigurationError) as error:
        load_settings(root=tmp_path)

    assert "ARGOS_LOG_LEVEL" in str(error.value)
    assert SECRET_VALUE not in str(error.value)


def test_invalid_log_level_from_env_file_is_refused_by_name_without_the_value(tmp_path: Path) -> None:
    write_env_file(tmp_path, f"ARGOS_LOG_LEVEL={SECRET_VALUE}\n")

    with pytest.raises(ConfigurationError) as error:
        load_settings(root=tmp_path)

    assert "ARGOS_LOG_LEVEL" in str(error.value)
    assert SECRET_VALUE not in str(error.value)


def test_unknown_argos_variable_from_environment_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARGOS_UNKNOWN_THING", SECRET_VALUE)

    with pytest.raises(ConfigurationError) as error:
        load_settings(root=tmp_path)

    assert "ARGOS_UNKNOWN_THING" in str(error.value)
    assert SECRET_VALUE not in str(error.value)


def test_unknown_argos_variable_from_env_file_is_refused(tmp_path: Path) -> None:
    write_env_file(tmp_path, f"ARGOS_UNKNOWN_THING={SECRET_VALUE}\n")

    with pytest.raises(ConfigurationError) as error:
        load_settings(root=tmp_path)

    assert "ARGOS_UNKNOWN_THING" in str(error.value)
    assert SECRET_VALUE not in str(error.value)


def test_variables_without_the_prefix_are_ignored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOMETHING_ELSE", "x")
    write_env_file(tmp_path, "OTHER_TOOL_SETTING=1\n")

    settings = load_settings(root=tmp_path)

    assert settings.log_level == "INFO"


def test_every_problem_is_reported_together(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARGOS_LOG_LEVEL", "LOUD")
    monkeypatch.setenv("ARGOS_UNKNOWN_THING", "1")

    with pytest.raises(ConfigurationError) as error:
        load_settings(root=tmp_path)

    assert {problem.variable for problem in error.value.problems} == {"ARGOS_LOG_LEVEL", "ARGOS_UNKNOWN_THING"}


def test_data_dir_that_is_a_file_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "taken").write_text("x")
    monkeypatch.setenv("ARGOS_DATA_DIR", "taken")

    with pytest.raises(ConfigurationError) as error:
        load_settings(root=tmp_path)

    assert "ARGOS_DATA_DIR" in str(error.value)


def test_data_dir_that_cannot_be_created_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "taken").write_text("x")
    monkeypatch.setenv("ARGOS_DATA_DIR", "taken/inside")

    with pytest.raises(ConfigurationError) as error:
        load_settings(root=tmp_path)

    assert "ARGOS_DATA_DIR" in str(error.value)


@pytest.mark.parametrize("blank", ["", "   ", "\t"])
def test_blank_data_dir_from_environment_is_refused_by_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, blank: str
) -> None:
    monkeypatch.setenv("ARGOS_DATA_DIR", blank)

    with pytest.raises(ConfigurationError) as error:
        load_settings(root=tmp_path)

    assert [problem.variable for problem in error.value.problems] == ["ARGOS_DATA_DIR"]


@pytest.mark.parametrize("line", ["ARGOS_DATA_DIR=", "ARGOS_DATA_DIR=   ", 'ARGOS_DATA_DIR=""'])
def test_blank_data_dir_from_env_file_is_refused_by_name(tmp_path: Path, line: str) -> None:
    write_env_file(tmp_path, line + "\n")

    with pytest.raises(ConfigurationError) as error:
        load_settings(root=tmp_path)

    assert [problem.variable for problem in error.value.problems] == ["ARGOS_DATA_DIR"]


def test_env_file_that_is_not_utf8_is_refused_without_a_traceback(tmp_path: Path) -> None:
    (tmp_path / ".env").write_bytes(b"ARGOS_LOG_LEVEL=\xff\xfe\x80\n")

    with pytest.raises(ConfigurationError) as error:
        load_settings(root=tmp_path)

    assert [problem.variable for problem in error.value.problems] == [".env"]
    assert str(tmp_path) not in str(error.value)


def test_the_aws_account_is_read_and_never_shown_by_the_settings(tmp_path: Path) -> None:
    write_env_file(tmp_path, "ARGOS_AWS_ACCOUNT_ID=000000001234\n")

    settings = load_settings(root=tmp_path)

    assert settings.aws_account_id is not None
    assert settings.aws_account_id.get_secret_value() == "000000001234"
    assert "000000001234" not in repr(settings)


def test_a_blank_aws_account_counts_as_unset(tmp_path: Path) -> None:
    write_env_file(tmp_path, "ARGOS_AWS_ACCOUNT_ID=\n")

    settings = load_settings(root=tmp_path)

    assert settings.aws_account_id is None


@pytest.mark.parametrize("value", ["0000-0000-1234", "1234", "00000000123a"])
def test_an_aws_account_without_twelve_digits_is_refused_without_echoing_it(tmp_path: Path, value: str) -> None:
    write_env_file(tmp_path, f"ARGOS_AWS_ACCOUNT_ID={value}\n")

    with pytest.raises(ConfigurationError) as error:
        load_settings(root=tmp_path)

    assert "ARGOS_AWS_ACCOUNT_ID" in str(error.value)
    assert "12 digits" in str(error.value)
    assert value not in str(error.value)
