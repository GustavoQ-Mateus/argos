import json
import re
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any, cast

from argos.platform.cloud.aws import AwsCli, Identity
from argos.platform.cloud.bundle import build_bundle
from argos.platform.cloud.errors import CloudError
from argos.platform.cloud.pricing import MACHINE_TYPE, Estimate, estimate
from argos.platform.cloud.redaction import mask_account, redact
from argos.platform.cloud.runner import CommandRunner
from argos.platform.cloud.terraform import Terraform
from argos.platform.manifest.errors import ManifestError
from argos.platform.manifest.service import NewEntry, add_file, hash_file

PROJECT = "argos"
DEFAULT_REGION = "us-east-1"
OPERATOR_ROLE = f"{PROJECT}-operator"
SESSION_POLICY = f"{PROJECT}-session-manager"
BUDGET = f"{PROJECT}-monthly"
NAME_PREFIX = f"{PROJECT}-"
STATE_PREFIX = f"{PROJECT}-tfstate-"
SESSION_PREFIX = f"{PROJECT}-session-"
SESSION_STATE_KEY = "session/terraform.tfstate"
INFRA_FOLDER = "infra"
DATA_SUBFOLDER = "carla-probe"
SESSION_FOLDER_FORMAT = "session-%Y%m%dT%H%M%SZ"
BUNDLE_PREFIX = "bundle/"
RESULTS_PREFIX = "results/"
DONE_KEY = f"{RESULTS_PREFIX}done.json"
SUCCESS_STATUS = "ok"
SCENARIO_RESULTS_PREFIX = f"{RESULTS_PREFIX}scenarios/"
ACTIVE_STATES = ("pending", "running")
RUN_PATTERN = re.compile(r"none|[a-z0-9]+(,[a-z0-9]+)*")
MINIMUM_MAX_MINUTES = 5
MAXIMUM_MINUTES = 360
MINIMUM_IDLE_MINUTES = 3
MINUTES_PER_HOUR = 60
RESULT_ORIGIN = "CARLA 1.0 probe session"
RESULT_LICENSE = "CC-BY"
RESULT_SOURCE_URL = "https://github.com/carla-simulator/carla"
CUT_CODES = ("tool_timeout", "interrupted")
UNKNOWN_MACHINE_CODE = "machine_exists"


@dataclass(frozen=True, slots=True)
class CloudContext:
    aws: AwsCli
    terraform: Terraform
    repository_root: Path
    data_dir: Path
    manifest_path: Path
    region: str
    expected_account: str | None


@dataclass(frozen=True, slots=True)
class UpOptions:
    run_tests: str = "none"
    max_minutes: int = 360
    idle_minutes: int = 30


@dataclass(frozen=True, slots=True)
class UpPlan:
    account: str
    region: str
    options: UpOptions
    estimate: Estimate
    zones: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class FileProblem:
    name: str
    reason: str


@dataclass(frozen=True, slots=True)
class FetchReport:
    files: int
    problems: tuple[FileProblem, ...]


@dataclass(frozen=True, slots=True)
class DownReport:
    destroyed: bool
    problems: tuple[FileProblem, ...]


@dataclass(frozen=True, slots=True)
class Resource:
    kind: str
    name: str
    expected: bool


def build_context(
    runner: CommandRunner,
    repository_root: Path,
    data_dir: Path,
    manifest_path: Path,
    profile: str | None,
    expected_account: str | None,
    region: str = DEFAULT_REGION,
) -> CloudContext:
    aws = AwsCli(runner, region, profile)
    terraform = Terraform(runner, repository_root / INFRA_FOLDER, region, profile, expected_account)
    return CloudContext(aws, terraform, repository_root, data_dir, manifest_path, region, expected_account)


def up(
    context: CloudContext,
    options: UpOptions,
    confirm: Callable[[UpPlan], bool],
    report_attempt: Callable[[str], None] = lambda zone: None,
) -> str | None:
    validate(options)
    identity = require_operator(context)
    if session_buckets(context):
        raise CloudError("session_exists", "a session still exists: run fetch and then down before another up")
    require_no_machine(context)
    zones = candidate_zones(context)
    cost = estimate(options.max_minutes / MINUTES_PER_HOUR)
    if not confirm(UpPlan(mask_account(identity.account), context.region, options, cost, zones)):
        return None
    bundle = context.data_dir / "cloud" / "bundle.zip"
    digest = build_bundle(context.repository_root, bundle)
    initialize_terraform(context)
    variables = {
        "instance_type": MACHINE_TYPE,
        "run_tests": options.run_tests,
        "max_minutes": str(options.max_minutes),
        "idle_minutes": str(options.idle_minutes),
        "bundle_path": bundle.resolve().as_posix(),
        "bundle_sha256": digest,
    }
    try:
        return apply_where_there_is_capacity(context, variables, zones, report_attempt)
    except KeyboardInterrupt:
        raise explained(context, CloudError("interrupted", "up was interrupted")) from None
    except CloudError as error:
        raise explained(context, error) from error


def explained(context: CloudContext, error: CloudError) -> CloudError:
    if error.code in CUT_CODES:
        advice = (
            "Before anything else, check that no terraform process is still running, as in "
            "docs/operacao/carla-na-aws.md. Then run argos cloud leftovers."
        )
    elif error.code == UNKNOWN_MACHINE_CODE:
        advice = (
            "Terraform may not know about that machine: end it as in docs/operacao/carla-na-aws.md "
            "before running argos cloud down."
        )
    else:
        advice = (
            "To clean up, run argos cloud down, with --delete-unfetched if the session never finished, "
            "and then argos cloud leftovers."
        )
    return CloudError(error.code, f"{error.message}\n{what_was_left(context)}\n{advice}")


def what_was_left(context: CloudContext) -> str:
    try:
        remaining = [resource for resource in leftovers(context) if not resource.expected]
    except CloudError as error:
        return f"Could not check what was left: {error.message}"
    if not remaining:
        return "Nothing was left behind."
    return "Left behind: " + ", ".join(f"{resource.kind} {resource.name}" for resource in remaining) + "."


def candidate_zones(context: CloudContext) -> tuple[str, ...]:
    zones = sorted(set(context.aws.offering_zones(MACHINE_TYPE)) & set(context.aws.default_subnet_zones()))
    if not zones:
        raise CloudError("no_zone", f"no zone with a default subnet offers {MACHINE_TYPE}")
    return tuple(zones)


def require_no_machine(context: CloudContext) -> None:
    states = [instance.state for instance in context.aws.tagged_instances(PROJECT) if instance.state != "terminated"]
    if states:
        raise CloudError(
            "machine_exists",
            f"there is already a project machine, in state {', '.join(states)}: run argos cloud leftovers",
        )


def apply_where_there_is_capacity(
    context: CloudContext,
    variables: Mapping[str, str],
    zones: Sequence[str],
    report_attempt: Callable[[str], None],
) -> str:
    for attempt, zone in enumerate(zones):
        if attempt:
            require_no_machine(context)
        report_attempt(zone)
        try:
            context.terraform.apply({**variables, "availability_zone": zone})
        except CloudError as error:
            if error.code != "no_capacity":
                raise
            continue
        return zone
    raise CloudError("no_capacity", f"no {MACHINE_TYPE} capacity in {', '.join(zones)}: try again later")


def fetch(context: CloudContext) -> FetchReport:
    require_operator(context)
    buckets = session_buckets(context)
    if not buckets:
        raise CloudError("no_session", "there is no session bucket to fetch from")
    files = 0
    problems: list[FileProblem] = []
    active = machine_is_active(context)
    for bucket in buckets:
        folder = session_folder(context, bucket)
        keys = remote_keys(context, bucket)
        damaged: list[FileProblem] = []
        for key in keys:
            problem = fetch_file(context, bucket, folder, key)
            if problem is None:
                files += 1
            else:
                damaged.append(problem)
        problems += with_session_problem(damaged, folder, keys, active)
    return FetchReport(files, tuple(problems))


def down(context: CloudContext, force: bool, confirm_loss: Callable[[Sequence[FileProblem]], bool]) -> DownReport:
    require_operator(context)
    problems = tuple(unsaved_work(context))
    if problems and not (force and confirm_loss(problems)):
        return DownReport(False, problems)
    initialize_terraform(context)
    context.terraform.destroy()
    return DownReport(True, problems)


def leftovers(context: CloudContext) -> list[Resource]:
    identity = require_operator(context)
    aws = context.aws
    found = [
        Resource("instance", instance.identifier, False)
        for instance in aws.tagged_instances(PROJECT)
        if instance.state != "terminated"
    ]
    found += [Resource("volume", name, False) for name in aws.tagged_volumes(PROJECT)]
    found += [Resource("security_group", name, False) for name in aws.tagged_security_groups(PROJECT)]
    found += [Resource("network_interface", name, False) for name in aws.tagged_network_interfaces(PROJECT)]
    found += named("bucket", aws.bucket_names(), lambda name: name.startswith(STATE_PREFIX))
    found += named("role", aws.role_names(), lambda name: name == OPERATOR_ROLE)
    found += named("instance_profile", aws.instance_profile_names(), lambda name: False)
    found += named("policy", aws.customer_policy_names(), lambda name: name == SESSION_POLICY)
    found += named("budget", aws.budgets_named(identity.account, BUDGET), lambda name: name == BUDGET)
    return [Resource(resource.kind, redact(resource.name), resource.expected) for resource in found]


def named(kind: str, names: Sequence[str], is_expected: Callable[[str], bool]) -> list[Resource]:
    return [Resource(kind, name, is_expected(name)) for name in names if name.startswith(NAME_PREFIX)]


def validate(options: UpOptions) -> None:
    if not RUN_PATTERN.fullmatch(options.run_tests):
        raise CloudError("invalid_option", "run must be none or a comma separated list of test ids")
    if not MINIMUM_MAX_MINUTES <= options.max_minutes <= MAXIMUM_MINUTES:
        raise CloudError("invalid_option", f"max minutes must be {MINIMUM_MAX_MINUTES} to {MAXIMUM_MINUTES}")
    if not MINIMUM_IDLE_MINUTES <= options.idle_minutes <= MAXIMUM_MINUTES:
        raise CloudError("invalid_option", f"idle minutes must be {MINIMUM_IDLE_MINUTES} to {MAXIMUM_MINUTES}")


def require_operator(context: CloudContext) -> Identity:
    if context.expected_account is None:
        raise CloudError(
            "expected_account_missing",
            "set ARGOS_AWS_ACCOUNT_ID in the .env file with the 12 digits of the AWS account, "
            "as in docs/operacao/carla-na-aws.md",
        )
    identity = context.aws.identity()
    if identity.account != context.expected_account:
        raise CloudError(
            "wrong_account",
            f"the credentials belong to account {mask_account(identity.account)}, "
            f"not to the expected {mask_account(context.expected_account)}",
        )
    if f":assumed-role/{OPERATOR_ROLE}/" not in identity.arn:
        raise CloudError(
            "operator_role_required",
            f"use a temporary session of the {OPERATOR_ROLE} role, through an AWS CLI profile with role_arn and "
            "source_profile, as in docs/operacao/carla-na-aws.md",
        )
    return identity


def session_buckets(context: CloudContext) -> list[str]:
    return [name for name in context.aws.bucket_names() if name.startswith(SESSION_PREFIX)]


def initialize_terraform(context: CloudContext) -> None:
    buckets = [name for name in context.aws.bucket_names() if name.startswith(STATE_PREFIX)]
    if len(buckets) != 1:
        raise CloudError("state_bucket_not_found", f"expected one {STATE_PREFIX} bucket, found {len(buckets)}")
    context.terraform.init(
        {
            "bucket": buckets[0],
            "key": SESSION_STATE_KEY,
            "region": context.region,
            "encrypt": "true",
            "use_lockfile": "true",
        }
    )


def remote_keys(context: CloudContext, bucket: str) -> list[str]:
    return [key for key in context.aws.object_keys(bucket) if not key.startswith(BUNDLE_PREFIX)]


def session_folder(context: CloudContext, bucket: str) -> Path:
    created = datetime.fromisoformat(context.aws.bucket_creation_times()[bucket])
    return context.data_dir / DATA_SUBFOLDER / created.astimezone(UTC).strftime(SESSION_FOLDER_FORMAT)


def local_path(folder: Path, key: str) -> Path:
    relative = PurePosixPath(key)
    if "\\" in key or ":" in key or relative.is_absolute() or ".." in relative.parts:
        raise CloudError("unsafe_object_name", f"refusing to write the object {key!r}")
    return folder / relative


def matches(path: Path, digest: str) -> bool:
    return path.is_file() and hash_file(path) == digest


def fetch_file(context: CloudContext, bucket: str, folder: Path, key: str) -> FileProblem | None:
    path = local_path(folder, key)
    recorded = context.aws.recorded_sha256(bucket, key)
    if recorded is None or not matches(path, recorded):
        path.parent.mkdir(parents=True, exist_ok=True)
        context.aws.download(bucket, key, path)
    if recorded is None:
        return FileProblem(key, "no_recorded_hash")
    if not matches(path, recorded):
        return FileProblem(key, "different_hash")
    if key.startswith(RESULTS_PREFIX) and not key.startswith(SCENARIO_RESULTS_PREFIX):
        register(context, path)
    return None


def register(context: CloudContext, path: Path) -> None:
    entry = NewEntry(RESULT_ORIGIN, RESULT_LICENSE, RESULT_SOURCE_URL)
    try:
        add_file(context.manifest_path, context.data_dir, path, entry)
    except ManifestError as error:
        raise CloudError(error.code, error.message) from error


def unsaved_work(context: CloudContext) -> list[FileProblem]:
    problems: list[FileProblem] = []
    active = machine_is_active(context)
    for bucket in session_buckets(context):
        keys = remote_keys(context, bucket)
        folder = session_folder(context, bucket)
        unsaved: list[FileProblem] = []
        for key in keys:
            reason = saved_problem(context, bucket, folder, key)
            if reason is not None:
                unsaved.append(FileProblem(key, reason))
        problems += with_session_problem(unsaved, folder, keys, active)
    return problems


def machine_is_active(context: CloudContext) -> bool:
    return any(instance.state in ACTIVE_STATES for instance in context.aws.tagged_instances(PROJECT))


def with_session_problem(
    problems: Sequence[FileProblem], folder: Path, keys: Collection[str], active: bool
) -> list[FileProblem]:
    found = session_problem(folder, keys, active)
    if found is None or any(problem.name == found.name for problem in problems):
        return list(problems)
    return [*problems, found]


def session_problem(folder: Path, keys: Collection[str], active: bool) -> FileProblem | None:
    if DONE_KEY not in keys:
        if active:
            return FileProblem("machine", "still_working")
        return FileProblem(DONE_KEY, "session_did_not_finish")
    if finished_well(local_path(folder, DONE_KEY)):
        return None
    return FileProblem(DONE_KEY, "session_failed")


def finished_well(done: Path) -> bool:
    try:
        document = json.loads(done.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(document, dict) and cast(dict[str, Any], document).get("status") == SUCCESS_STATUS


def saved_problem(context: CloudContext, bucket: str, folder: Path, key: str) -> str | None:
    path = local_path(folder, key)
    recorded = context.aws.recorded_sha256(bucket, key)
    if recorded is None:
        return "no_recorded_hash"
    if not path.is_file():
        return "not_downloaded"
    return None if hash_file(path) == recorded else "different_hash"
