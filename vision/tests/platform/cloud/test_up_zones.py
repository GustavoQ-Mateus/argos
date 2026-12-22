import pytest
from tests.platform.cloud.support import SESSION_BUCKET, FakeCloud
from tests.platform.cloud.test_up import accept, terraform_variables

from argos.platform.cloud.errors import CloudError
from argos.platform.cloud.service import CloudContext, UpOptions, UpPlan, up

NO_CAPACITY = (
    "Error: creating EC2 Instance: operation error EC2: RunInstances, exceeded maximum number of attempts, 8, "
    "api error InsufficientInstanceCapacity: We currently do not have sufficient g6.2xlarge capacity."
)


def zones_applied(cloud: FakeCloud) -> list[str]:
    return [variables["availability_zone"] for variables in terraform_variables(cloud, "apply")]


def test_up_moves_to_the_next_zone_in_a_fixed_order_until_one_has_capacity(
    cloud: FakeCloud, context: CloudContext
) -> None:
    cloud.apply_outcomes = [NO_CAPACITY, NO_CAPACITY, None]
    tried: list[str] = []

    zone = up(context, UpOptions(), accept, tried.append)

    assert zone == "zone-c"
    assert tried == zones_applied(cloud) == ["zone-a", "zone-b", "zone-c"]


def test_up_asks_once_and_shows_the_zones_it_may_use(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.apply_outcomes = [NO_CAPACITY, None]
    plans: list[UpPlan] = []

    def confirm(plan: UpPlan) -> bool:
        plans.append(plan)
        return True

    up(context, UpOptions(), confirm)

    assert [plan.zones for plan in plans] == [("zone-a", "zone-b", "zone-c")]


def test_up_stops_when_every_zone_is_full(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.apply_outcomes = [NO_CAPACITY] * 3

    with pytest.raises(CloudError) as error:
        up(context, UpOptions(), accept)

    assert error.value.code == "no_capacity"
    assert "zone-a, zone-b, zone-c" in error.value.message
    assert zones_applied(cloud) == ["zone-a", "zone-b", "zone-c"]


@pytest.mark.parametrize("state", ["pending", "running", "shutting-down", "stopped"])
def test_up_does_not_try_another_zone_while_a_machine_exists(
    cloud: FakeCloud, context: CloudContext, state: str
) -> None:
    cloud.apply_outcomes = [NO_CAPACITY, None]
    cloud.instance_after_a_failed_apply = state

    with pytest.raises(CloudError) as error:
        up(context, UpOptions(), accept)

    assert error.value.code == "machine_exists"
    assert "end it as in docs/operacao/carla-na-aws.md before running argos cloud down" in error.value.message
    assert zones_applied(cloud) == ["zone-a"]


def test_up_refuses_when_a_machine_is_left_without_its_bucket(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.instances = [{"id": "i-0000000000000abcd", "state": "running"}]

    with pytest.raises(CloudError) as error:
        up(context, UpOptions(), accept)

    assert error.value.code == "machine_exists"
    assert cloud.terraform_commands() == []


@pytest.mark.parametrize(
    "outcome",
    ["Error: creating EC2 Instance: api error UnauthorizedOperation", CloudError("tool_timeout", "cut")],
)
def test_up_does_not_try_another_zone_after_any_other_failure(
    cloud: FakeCloud, context: CloudContext, outcome: str | CloudError
) -> None:
    cloud.apply_outcomes = [outcome, None]

    with pytest.raises(CloudError):
        up(context, UpOptions(), accept)

    assert zones_applied(cloud) == ["zone-a"]


def test_up_finds_the_capacity_error_even_far_from_the_end_of_the_output(
    cloud: FakeCloud, context: CloudContext
) -> None:
    cloud.apply_outcomes = [NO_CAPACITY + "\nmore details" * 400, None]

    assert up(context, UpOptions(), accept) == "zone-b"


def test_up_refuses_when_no_zone_offers_the_machine(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.offering_zones = []

    with pytest.raises(CloudError) as error:
        up(context, UpOptions(), accept)

    assert error.value.code == "no_zone"
    assert cloud.terraform_commands() == []


def test_after_a_refused_machine_up_says_what_stayed_and_how_to_clean(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.apply_outcomes = ["Error: api error UnauthorizedOperation"]

    with pytest.raises(CloudError) as error:
        up(context, UpOptions(), accept)

    assert error.value.code == "terraform_failed"
    assert "UnauthorizedOperation" in error.value.message
    assert f"Left behind: bucket {SESSION_BUCKET}." in error.value.message
    assert "argos cloud down" in error.value.message


@pytest.mark.parametrize(
    ("outcome", "code"), [(CloudError("tool_timeout", "cut"), "tool_timeout"), (KeyboardInterrupt(), "interrupted")]
)
def test_after_a_cut_up_asks_to_check_that_terraform_stopped_before_cleaning(
    cloud: FakeCloud, context: CloudContext, outcome: BaseException, code: str
) -> None:
    cloud.apply_outcomes = [outcome]
    cloud.instance_after_a_failed_apply = "pending"

    with pytest.raises(CloudError) as error:
        up(context, UpOptions(), accept)

    assert error.value.code == code
    assert "no terraform process is still running" in error.value.message
    assert "instance i-****abcd" in error.value.message


def test_up_still_reports_the_failure_when_what_stayed_cannot_be_listed(
    cloud: FakeCloud, context: CloudContext
) -> None:
    cloud.apply_outcomes = ["Error: the first failure"]
    cloud.roles_error = "AccessDenied"

    with pytest.raises(CloudError) as error:
        up(context, UpOptions(), accept)

    assert "the first failure" in error.value.message
    assert "Could not check what was left" in error.value.message
    assert "AccessDenied" in error.value.message
