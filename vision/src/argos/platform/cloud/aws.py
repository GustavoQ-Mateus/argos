import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from argos.platform.cloud.errors import CloudError
from argos.platform.cloud.runner import CommandRunner

READ_TIMEOUT_SECONDS = 60
TRANSFER_TIMEOUT_SECONDS = 900
ERROR_TAIL_CHARACTERS = 600


@dataclass(frozen=True, slots=True)
class Identity:
    account: str
    arn: str


@dataclass(frozen=True, slots=True)
class Instance:
    identifier: str
    state: str


class AwsCli:
    def __init__(self, runner: CommandRunner, region: str, profile: str | None) -> None:
        self._runner = runner
        self._region = region
        self._profile = profile

    def identity(self) -> Identity:
        response = self._call(["sts", "get-caller-identity"])
        return Identity(response["Account"], response["Arn"])

    def bucket_names(self) -> list[str]:
        return [bucket["Name"] for bucket in self._call(["s3api", "list-buckets"]).get("Buckets", [])]

    def bucket_creation_times(self) -> dict[str, str]:
        buckets = self._call(["s3api", "list-buckets"]).get("Buckets", [])
        return {bucket["Name"]: bucket["CreationDate"] for bucket in buckets}

    def object_keys(self, bucket: str) -> list[str]:
        response = self._call(["s3api", "list-objects-v2", "--bucket", bucket])
        return [item["Key"] for item in response.get("Contents", [])]

    def recorded_sha256(self, bucket: str, key: str) -> str | None:
        response = self._call(["s3api", "head-object", "--bucket", bucket, "--key", key])
        return response.get("Metadata", {}).get("sha256")

    def download(self, bucket: str, key: str, destination: Path) -> None:
        self._call(
            ["s3api", "get-object", "--bucket", bucket, "--key", key, str(destination.resolve())],
            TRANSFER_TIMEOUT_SECONDS,
        )

    def tagged_instances(self, project: str) -> list[Instance]:
        response = self._call(["ec2", "describe-instances", "--filters", f"Name=tag:project,Values={project}"])
        return [
            Instance(instance["InstanceId"], instance["State"]["Name"])
            for reservation in response.get("Reservations", [])
            for instance in reservation["Instances"]
        ]

    def tagged_volumes(self, project: str) -> list[str]:
        return self._tagged("describe-volumes", "Volumes", "VolumeId", project)

    def tagged_security_groups(self, project: str) -> list[str]:
        return self._tagged("describe-security-groups", "SecurityGroups", "GroupId", project)

    def tagged_network_interfaces(self, project: str) -> list[str]:
        return self._tagged("describe-network-interfaces", "NetworkInterfaces", "NetworkInterfaceId", project)

    def offering_zones(self, instance_type: str) -> list[str]:
        response = self._call(
            [
                "ec2",
                "describe-instance-type-offerings",
                "--location-type",
                "availability-zone",
                "--filters",
                f"Name=instance-type,Values={instance_type}",
            ]
        )
        return [offering["Location"] for offering in response.get("InstanceTypeOfferings", [])]

    def default_subnet_zones(self) -> list[str]:
        response = self._call(["ec2", "describe-subnets", "--filters", "Name=default-for-az,Values=true"])
        return [subnet["AvailabilityZone"] for subnet in response.get("Subnets", [])]

    def role_names(self) -> list[str]:
        return [role["RoleName"] for role in self._call(["iam", "list-roles"]).get("Roles", [])]

    def instance_profile_names(self) -> list[str]:
        response = self._call(["iam", "list-instance-profiles"])
        return [profile["InstanceProfileName"] for profile in response.get("InstanceProfiles", [])]

    def customer_policy_names(self) -> list[str]:
        response = self._call(["iam", "list-policies", "--scope", "Local"])
        return [policy["PolicyName"] for policy in response.get("Policies", [])]

    def budgets_named(self, account: str, name: str) -> list[str]:
        try:
            response = self._call(["budgets", "describe-budget", "--account-id", account, "--budget-name", name])
        except CloudError as error:
            if "NotFoundException" in error.message:
                return []
            raise
        return [response["Budget"]["BudgetName"]]

    def _tagged(self, operation: str, collection: str, identifier: str, project: str) -> list[str]:
        response = self._call(["ec2", operation, "--filters", f"Name=tag:project,Values={project}"])
        return [item[identifier] for item in response.get(collection, [])]

    def _call(self, arguments: Sequence[str], timeout_seconds: int = READ_TIMEOUT_SECONDS) -> dict[str, Any]:
        command = ["aws", *arguments, "--region", self._region, "--output", "json"]
        if self._profile is not None:
            command += ["--profile", self._profile]
        result = self._runner.run(command, timeout_seconds, {"AWS_PAGER": ""})
        if result.exit_code != 0:
            detail = result.stderr.strip()[-ERROR_TAIL_CHARACTERS:]
            raise CloudError("aws_failed", f"aws {arguments[0]} {arguments[1]}: {detail}")
        return json.loads(result.stdout) if result.stdout.strip() else {}
