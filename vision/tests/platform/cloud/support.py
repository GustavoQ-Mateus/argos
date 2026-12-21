import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from argos.platform.cloud.runner import CommandResult

ACCOUNT = "000000001234"
OPERATOR_ARN = f"arn:aws:sts::{ACCOUNT}:assumed-role/argos-operator/session"
USER_ARN = f"arn:aws:iam::{ACCOUNT}:user/example"
STATE_BUCKET = "argos-tfstate-example"
SESSION_BUCKET = "argos-session-example"
BUCKET_CREATED = "2026-12-20T20:55:35+00:00"
SESSION_FOLDER = "session-20261220T205535Z"
INSTANCE_ID = "i-0000000000000abcd"


@dataclass(frozen=True, slots=True)
class FakeObject:
    content: bytes
    sha256: str | None

    @staticmethod
    def of(content: bytes) -> "FakeObject":
        return FakeObject(content, hashlib.sha256(content).hexdigest())


@dataclass
class FakeCloud:
    arn: str = OPERATOR_ARN
    buckets: dict[str, dict[str, FakeObject]] = field(default_factory=lambda: {STATE_BUCKET: {}})
    instances: list[dict[str, str]] = field(default_factory=list[dict[str, str]])
    volumes: list[str] = field(default_factory=list[str])
    security_groups: list[str] = field(default_factory=list[str])
    network_interfaces: list[str] = field(default_factory=list[str])
    roles: list[str] = field(default_factory=lambda: ["argos-operator", "unrelated"])
    instance_profiles: list[str] = field(default_factory=list[str])
    policies: list[str] = field(default_factory=lambda: ["argos-session-manager"])
    budgets: list[str] = field(default_factory=lambda: ["argos-monthly"])
    terraform_error: str | None = None
    roles_error: str | None = None
    apply_outcomes: list[str | BaseException | None] = field(default_factory=list[str | BaseException | None])
    instance_after_a_failed_apply: str | None = None
    offering_zones: list[str] = field(default_factory=lambda: ["zone-c", "zone-a", "zone-b", "zone-e"])
    subnet_zones: list[str] = field(default_factory=lambda: ["zone-a", "zone-b", "zone-c", "zone-d"])
    calls: list[list[str]] = field(default_factory=list[list[str]])
    terraform_environments: list[dict[str, str]] = field(default_factory=list[dict[str, str]])

    def terraform_commands(self) -> list[str]:
        return [call[2] for call in self.calls if call[0] == "terraform"]

    def add_session(self, files: Mapping[str, bytes] | None = None, state: str = "running") -> None:
        self.buckets[SESSION_BUCKET] = {key: FakeObject.of(content) for key, content in (files or {}).items()}
        self.instances = [{"id": INSTANCE_ID, "state": state}]

    def run(
        self, arguments: Sequence[str], timeout_seconds: int, environment: Mapping[str, str] | None = None
    ) -> CommandResult:
        self.calls.append(list(arguments))
        if arguments[0] == "terraform":
            self.terraform_environments.append(dict(environment or {}))
            return self._terraform(arguments[2])
        return self._aws(arguments)

    def _terraform(self, command: str) -> CommandResult:
        if self.terraform_error is not None and command != "init":
            return CommandResult(1, "", self.terraform_error)
        if command == "apply":
            outcome = self.apply_outcomes.pop(0) if self.apply_outcomes else None
            if outcome is not None:
                return self._failed_apply(outcome)
            self.add_session()
        if command == "destroy":
            self.buckets.pop(SESSION_BUCKET, None)
            self.instances = []
        return CommandResult(0, "", "")

    def _failed_apply(self, outcome: str | BaseException) -> CommandResult:
        self.buckets.setdefault(SESSION_BUCKET, {})
        if self.instance_after_a_failed_apply is not None:
            self.instances = [{"id": INSTANCE_ID, "state": self.instance_after_a_failed_apply}]
        if isinstance(outcome, BaseException):
            raise outcome
        return CommandResult(1, "", outcome)

    def _aws(self, arguments: Sequence[str]) -> CommandResult:
        options = {name: arguments[index + 1] for index, name in enumerate(arguments[:-1]) if name.startswith("--")}
        handlers: dict[tuple[str, str], Any] = {
            ("sts", "get-caller-identity"): lambda: {"Account": ACCOUNT, "Arn": self.arn},
            ("s3api", "list-buckets"): lambda: {
                "Buckets": [{"Name": name, "CreationDate": BUCKET_CREATED} for name in self.buckets]
            },
            ("s3api", "list-objects-v2"): lambda: {
                "Contents": [{"Key": key} for key in sorted(self.buckets[options["--bucket"]])]
            },
            ("s3api", "head-object"): lambda: self._head(options),
            ("s3api", "get-object"): lambda: self._download(arguments, options),
            ("ec2", "describe-instances"): lambda: {
                "Reservations": [
                    {"Instances": [{"InstanceId": item["id"], "State": {"Name": item["state"]}}]}
                    for item in self.instances
                ]
            },
            ("ec2", "describe-instance-type-offerings"): lambda: {
                "InstanceTypeOfferings": [{"Location": zone} for zone in self.offering_zones]
            },
            ("ec2", "describe-subnets"): lambda: {
                "Subnets": [{"AvailabilityZone": zone} for zone in self.subnet_zones]
            },
            ("ec2", "describe-volumes"): lambda: {"Volumes": [{"VolumeId": name} for name in self.volumes]},
            ("ec2", "describe-security-groups"): lambda: {
                "SecurityGroups": [{"GroupId": name} for name in self.security_groups]
            },
            ("ec2", "describe-network-interfaces"): lambda: {
                "NetworkInterfaces": [{"NetworkInterfaceId": name} for name in self.network_interfaces]
            },
            ("iam", "list-roles"): lambda: self._roles(),
            ("iam", "list-instance-profiles"): lambda: {
                "InstanceProfiles": [{"InstanceProfileName": name} for name in self.instance_profiles]
            },
            ("iam", "list-policies"): lambda: {"Policies": [{"PolicyName": name} for name in self.policies]},
            ("budgets", "describe-budget"): lambda: self._budget(options),
        }
        response = handlers[(arguments[1], arguments[2])]()
        if isinstance(response, CommandResult):
            return response
        return CommandResult(0, json.dumps(response), "")

    def _roles(self) -> dict[str, object] | CommandResult:
        if self.roles_error is not None:
            return CommandResult(254, "", self.roles_error)
        return {"Roles": [{"RoleName": name} for name in self.roles]}

    def _budget(self, options: dict[str, str]) -> dict[str, object] | CommandResult:
        name = options["--budget-name"]
        if name not in self.budgets:
            return CommandResult(
                254, "", f"An error occurred (NotFoundException) when calling the DescribeBudget operation: {name}"
            )
        return {"Budget": {"BudgetName": name}}

    def _head(self, options: dict[str, str]) -> dict[str, object]:
        stored = self.buckets[options["--bucket"]][options["--key"]]
        return {"Metadata": {} if stored.sha256 is None else {"sha256": stored.sha256}}

    def _download(self, arguments: Sequence[str], options: dict[str, str]) -> dict[str, object]:
        destination = Path(next(value for value in arguments[3:] if Path(value).is_absolute()))
        destination.write_bytes(self.buckets[options["--bucket"]][options["--key"]].content)
        return {}
