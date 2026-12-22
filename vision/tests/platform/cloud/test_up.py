import itertools
import re
import zipfile
from pathlib import Path

import pytest
from tests.platform.cloud.support import ACCOUNT, SESSION_BUCKET, USER_ARN, FakeCloud

from argos.platform.cloud.bundle import build_bundle
from argos.platform.cloud.errors import CloudError
from argos.platform.cloud.pricing import estimate
from argos.platform.cloud.service import CloudContext, UpOptions, UpPlan, down, up

INFRA_VARIABLES = Path(__file__).parents[4] / "infra" / "variables.tf"


def refuse(plan: UpPlan) -> bool:
    return False


def accept(plan: UpPlan) -> bool:
    return True


@pytest.mark.parametrize(
    "arn",
    [USER_ARN, f"arn:aws:sts::{ACCOUNT}:assumed-role/another-role/session", f"arn:aws:iam::{ACCOUNT}:root"],
)
def test_up_refuses_anything_but_the_operator_role(cloud: FakeCloud, context: CloudContext, arn: str) -> None:
    cloud.arn = arn

    with pytest.raises(CloudError) as error:
        up(context, UpOptions(), accept)

    assert error.value.code == "operator_role_required"
    assert "argos-operator" in error.value.message
    assert ACCOUNT not in error.value.message
    assert cloud.terraform_commands() == []


def test_up_without_confirmation_creates_nothing(cloud: FakeCloud, context: CloudContext) -> None:
    created = up(context, UpOptions(), refuse)

    assert not created
    assert cloud.terraform_commands() == []


def test_up_shows_account_region_and_cost_before_applying(cloud: FakeCloud, context: CloudContext) -> None:
    seen: list[tuple[UpPlan, list[str]]] = []

    def confirm(plan: UpPlan) -> bool:
        seen.append((plan, cloud.terraform_commands()))
        return True

    created = up(context, UpOptions(run_tests="smoke", max_minutes=60, idle_minutes=5), confirm)

    plan, commands_before_confirmation = seen[0]
    assert created
    assert commands_before_confirmation == []
    assert plan.account == "********1234"
    assert plan.region == "us-east-1"
    assert plan.estimate.total_usd == pytest.approx(estimate(1.0).total_usd)
    assert cloud.terraform_commands() == ["init", "apply"]


def test_up_passes_the_options_and_the_bundle_hash_to_terraform(cloud: FakeCloud, context: CloudContext) -> None:
    up(context, UpOptions(run_tests="t01,t02", max_minutes=15, idle_minutes=4), accept)

    apply = next(call for call in cloud.calls if call[0] == "terraform" and call[2] == "apply")
    assert "run_tests=t01,t02" in apply
    assert "max_minutes=15" in apply
    assert "idle_minutes=4" in apply
    assert any(value.startswith("bundle_sha256=") and len(value) == len("bundle_sha256=") + 64 for value in apply)


def test_up_keeps_the_account_number_out_of_every_command_line(cloud: FakeCloud, context: CloudContext) -> None:
    up(context, UpOptions(), accept)

    assert not [argument for call in cloud.calls for argument in call if ACCOUNT in argument]


def test_up_refuses_while_a_session_exists(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.add_session()

    with pytest.raises(CloudError) as error:
        up(context, UpOptions(), accept)

    assert error.value.code == "session_exists"
    assert cloud.terraform_commands() == []


@pytest.mark.parametrize(
    "options",
    [
        UpOptions(run_tests="t01; rm -rf"),
        UpOptions(max_minutes=361),
        UpOptions(max_minutes=4),
        UpOptions(idle_minutes=2),
    ],
)
def test_up_refuses_options_outside_the_limits(cloud: FakeCloud, context: CloudContext, options: UpOptions) -> None:
    with pytest.raises(CloudError) as error:
        up(context, options, accept)

    assert error.value.code == "invalid_option"
    assert cloud.calls == []


def test_terraform_failure_is_reported_with_the_account_masked(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.terraform_error = f"Error: AccessDenied for arn:aws:sts::{ACCOUNT}:assumed-role/argos-operator/session"

    with pytest.raises(CloudError) as error:
        up(context, UpOptions(), accept)

    assert error.value.code == "terraform_failed"
    assert "AccessDenied" in error.value.message
    assert ACCOUNT not in error.value.message
    assert SESSION_BUCKET not in cloud.buckets


def test_bundle_is_reproducible_and_uses_unix_line_endings(repository: Path) -> None:
    first = build_bundle(repository, repository / "data" / "first.zip")
    second = build_bundle(repository, repository / "data" / "second.zip")

    with zipfile.ZipFile(repository / "data" / "first.zip") as archive:
        assert sorted(archive.namelist()) == [
            "machine/pins.env",
            "machine/run.sh",
            "vision/pyproject.toml",
            "vision/scenarios/val01.json",
            "vision/src/argos/__init__.py",
            "vision/src/argos/module.py",
            "vision/uv.lock",
        ]
        assert archive.read("machine/run.sh") == b"#!/bin/bash\ntrue\n"
    assert first == second


def test_estimate_adds_machine_disk_and_address() -> None:
    session = estimate(6.0, volume_gb=150)

    assert session.hourly_usd == pytest.approx(0.9776 + 0.005 + 150 * 0.08 / 730)
    assert session.total_usd == pytest.approx(session.hourly_usd * 6)


def terraform_variables(cloud: FakeCloud, command: str) -> list[dict[str, str]]:
    calls = [call for call in cloud.calls if call[0] == "terraform" and call[2] == command]
    return [dict(value.split("=", 1) for name, value in itertools.pairwise(call) if name == "-var") for call in calls]


def test_up_gives_up_early_on_a_refused_machine_and_down_keeps_the_provider_default(
    cloud: FakeCloud, context: CloudContext
) -> None:
    up(context, UpOptions(), accept)
    down(context, True, lambda problems: True)

    assert terraform_variables(cloud, "apply")[0]["provider_max_retries"] == "8"
    assert "provider_max_retries" not in terraform_variables(cloud, "destroy")[0]


def test_every_variable_given_to_terraform_is_declared(cloud: FakeCloud, context: CloudContext) -> None:
    declared = set(re.findall(r'^variable "(\w+)"', INFRA_VARIABLES.read_text(encoding="utf-8"), re.MULTILINE))

    up(context, UpOptions(), accept)

    assert set(terraform_variables(cloud, "apply")[0]) <= declared
