from tests.platform.cloud.support import INSTANCE_ID, FakeCloud

from argos.platform.cloud.service import CloudContext, leftovers


def test_only_the_permanent_base_is_listed_after_down(cloud: FakeCloud, context: CloudContext) -> None:
    resources = leftovers(context)

    assert all(resource.expected for resource in resources)
    assert sorted(resource.kind for resource in resources) == ["bucket", "budget", "policy", "role"]


def test_anything_else_with_the_project_tag_or_name_is_a_leftover(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.add_session()
    cloud.volumes = ["vol-0000000000000abcd"]
    cloud.security_groups = ["sg-0000000000000abcd"]
    cloud.network_interfaces = ["eni-0000000000000abcd"]
    cloud.roles.append("argos-session-example")
    cloud.instance_profiles.append("argos-session-example")

    unexpected = [resource for resource in leftovers(context) if not resource.expected]

    assert sorted(resource.kind for resource in unexpected) == [
        "bucket",
        "instance",
        "instance_profile",
        "network_interface",
        "role",
        "security_group",
        "volume",
    ]


def test_identifiers_are_masked(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.add_session()

    names = [resource.name for resource in leftovers(context)]

    assert INSTANCE_ID not in names
    assert "i-****abcd" in names


def test_terminated_machines_are_not_leftovers(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.instances = [{"id": INSTANCE_ID, "state": "terminated"}]

    assert [resource for resource in leftovers(context) if resource.kind == "instance"] == []
