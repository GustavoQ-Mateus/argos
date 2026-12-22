from collections.abc import Mapping, Sequence
from pathlib import Path

from argos.platform.cloud.errors import CloudError
from argos.platform.cloud.runner import CommandRunner

INIT_TIMEOUT_SECONDS = 600
CHANGE_TIMEOUT_SECONDS = 1200
APPLY_MAXIMUM_ATTEMPTS = 8
ERROR_TAIL_CHARACTERS = 2000
NO_CAPACITY_ERROR = "InsufficientInstanceCapacity"


class Terraform:
    def __init__(
        self,
        runner: CommandRunner,
        directory: Path,
        region: str,
        profile: str | None,
        expected_account: str | None,
    ) -> None:
        self._runner = runner
        self._directory = directory
        self._environment = {"TF_IN_AUTOMATION": "1", "TF_INPUT": "0", "AWS_REGION": region}
        if profile is not None:
            self._environment["AWS_PROFILE"] = profile
        if expected_account is not None:
            self._environment["TF_VAR_expected_account_id"] = expected_account

    def init(self, backend: Mapping[str, str]) -> None:
        settings = [f"-backend-config={name}={value}" for name, value in backend.items()]
        self._run("init", ["-reconfigure", "-lockfile=readonly", *settings], INIT_TIMEOUT_SECONDS)

    def apply(self, variables: Mapping[str, str]) -> None:
        chosen = {**variables, "provider_max_retries": str(APPLY_MAXIMUM_ATTEMPTS)}
        values = [argument for name, value in chosen.items() for argument in ("-var", f"{name}={value}")]
        self._run("apply", ["-auto-approve", *values], CHANGE_TIMEOUT_SECONDS)

    def destroy(self) -> None:
        self._run("destroy", ["-auto-approve"], CHANGE_TIMEOUT_SECONDS)

    def _run(self, command: str, arguments: Sequence[str], timeout_seconds: int) -> None:
        result = self._runner.run(
            ["terraform", f"-chdir={self._directory}", command, "-input=false", "-no-color", *arguments],
            timeout_seconds,
            self._environment,
        )
        if result.exit_code != 0:
            output = (result.stderr or result.stdout).strip()
            code = "no_capacity" if NO_CAPACITY_ERROR in output else "terraform_failed"
            raise CloudError(code, f"terraform {command}: {output[-ERROR_TAIL_CHARACTERS:]}")
