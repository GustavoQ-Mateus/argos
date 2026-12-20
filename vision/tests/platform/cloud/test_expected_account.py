from collections.abc import Callable
from dataclasses import replace

import pytest
from tests.platform.cloud.support import ACCOUNT, FakeCloud

from argos.platform.cloud.errors import CloudError
from argos.platform.cloud.service import CloudContext, UpOptions, down, fetch, leftovers, up

OTHER_ACCOUNT = "000000009876"

Operation = Callable[[CloudContext], object]

OPERATIONS: list[Operation] = [
    lambda context: up(context, UpOptions(), lambda plan: True),
    fetch,
    lambda context: down(context, False, lambda problems: True),
    leftovers,
]


@pytest.mark.parametrize("operation", OPERATIONS, ids=["up", "fetch", "down", "leftovers"])
def test_every_operation_without_an_expected_account_calls_nothing(
    cloud: FakeCloud, context: CloudContext, operation: Operation
) -> None:
    with pytest.raises(CloudError) as error:
        operation(replace(context, expected_account=None))

    assert error.value.code == "expected_account_missing"
    assert "ARGOS_AWS_ACCOUNT_ID" in error.value.message
    assert cloud.calls == []


@pytest.mark.parametrize("operation", OPERATIONS, ids=["up", "fetch", "down", "leftovers"])
def test_every_operation_on_another_account_is_refused(
    cloud: FakeCloud, context: CloudContext, operation: Operation
) -> None:
    with pytest.raises(CloudError) as error:
        operation(replace(context, expected_account=OTHER_ACCOUNT))

    assert error.value.code == "wrong_account"
    assert "********1234" in error.value.message
    assert "********9876" in error.value.message
    assert ACCOUNT not in error.value.message
    assert OTHER_ACCOUNT not in error.value.message
    assert [call[1] for call in cloud.calls] == ["sts"]


def test_terraform_gets_the_expected_account_by_environment(cloud: FakeCloud, context: CloudContext) -> None:
    up(context, UpOptions(), lambda plan: True)

    assert [environment["TF_VAR_expected_account_id"] for environment in cloud.terraform_environments] == [
        ACCOUNT,
        ACCOUNT,
    ]
