from pathlib import Path

from argos.platform.experiments.tracker import tracking_uri
from argos.platform.experiments.ui import LOCAL_HOST, ui_arguments, ui_environment


def test_ui_listens_only_on_the_local_address(tmp_path: Path) -> None:
    arguments = ui_arguments(tmp_path, 5000)

    assert LOCAL_HOST == "127.0.0.1"
    assert arguments[arguments.index("--host") + 1] == "127.0.0.1"
    assert "0.0.0.0" not in arguments
    assert "--disable-security-middleware" not in arguments


def test_ui_uses_the_stores_inside_the_data_folder_only(tmp_path: Path) -> None:
    arguments = ui_arguments(tmp_path, 5000)

    assert arguments[arguments.index("--backend-store-uri") + 1] == tracking_uri(tmp_path)
    assert arguments[arguments.index("--default-artifact-root") + 1] == (tmp_path / "mlflow" / "artifacts").as_uri()
    assert "--no-serve-artifacts" in arguments
    assert not any("mlruns" in argument or "mlartifacts" in argument for argument in arguments)


def test_ui_port_is_passed_through(tmp_path: Path) -> None:
    arguments = ui_arguments(tmp_path, 5123)

    assert arguments[arguments.index("--port") + 1] == "5123"


def test_ui_process_environment_disables_usage_tracking() -> None:
    environment = ui_environment({"PATH": "x", "MLFLOW_TRACKING_URI": "http://elsewhere"})

    assert environment["MLFLOW_DISABLE_TELEMETRY"] == "true"
    assert environment["DO_NOT_TRACK"] == "true"
    assert "MLFLOW_TRACKING_URI" not in environment
    assert environment["PATH"] == "x"
