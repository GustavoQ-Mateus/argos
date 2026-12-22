import argparse
import json
import re
import subprocess
import sys
import tomllib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ACCEPTED_PATTERNS = (
    r"mit( license)?",
    r"bsd( license)?",
    r"bsd[- ][23][- ]clause( license)?",
    r"(new|simplified) bsd license",
    r"apache([- ]software license|[- ]2\.0| license,? version 2\.0)?",
    r"apache[- ]license 2\.0",
    r"isc( license( \(iscl\))?)?",
    r"zlib( license)?",
    r"psf([- ]2\.0)?|python software foundation license",
    r"mpl-2\.0|mozilla public license 2\.0( \(mpl 2\.0\))?",
    r"lgpl-[0-9.]+(-only|-or-later)?|gnu lesser general public license.*",
)
COPYLEFT_PATTERN = re.compile(r"(?<![a-z])a?gpl|gnu (affero )?general public license")
LICENSE_KEY_LENGTH = 120
DEFAULT_EXCEPTIONS = Path(__file__).resolve().parents[1] / "license-exceptions.toml"
OR_SEPARATOR = re.compile(r"\s+or\s+", re.IGNORECASE)
AND_SEPARATOR = re.compile(r"\s+and\s+", re.IGNORECASE)
NAME_SEPARATORS = re.compile(r"[-_.]+")
ROOT_PACKAGE = "argos"


@dataclass(frozen=True, slots=True)
class PackageLicense:
    name: str
    version: str
    license: str


@dataclass(frozen=True, slots=True)
class LicenseException:
    package: str
    license: str
    reason: str
    group: str | None = None


@dataclass(frozen=True, slots=True)
class Violation:
    package: str
    license: str
    cause: str


def normalize_name(name: str) -> str:
    return NAME_SEPARATORS.sub("-", name).lower()


def collapse_whitespace(text: str) -> str:
    return " ".join(text.split())


def license_key(text: str) -> str:
    return collapse_whitespace(text)[:LICENSE_KEY_LENGTH]


def is_accepted_term(term: str, patterns: Sequence[str]) -> bool:
    cleaned = term.strip().lower()
    return any(re.fullmatch(pattern, cleaned) for pattern in patterns)


def is_accepted(license_text: str, patterns: Sequence[str] = ACCEPTED_PATTERNS) -> bool:
    terms = [term for term in license_text.split(";") if len(collapse_whitespace(term)) <= LICENSE_KEY_LENGTH]
    for alternative in (part for term in terms for part in OR_SEPARATOR.split(term)):
        parts = [part for part in AND_SEPARATOR.split(alternative) if part.strip()]
        if parts and all(is_accepted_term(part, patterns) for part in parts):
            return True
    return False


def mentions_copyleft(license_text: str) -> bool:
    return COPYLEFT_PATTERN.search(license_text.lower()) is not None


def find_exception(package: PackageLicense, exceptions: Sequence[LicenseException]) -> LicenseException | None:
    for exception in exceptions:
        if normalize_name(exception.package) == normalize_name(package.name) and license_key(
            exception.license
        ) == license_key(package.license):
            return exception
    return None


def check_packages(
    packages: Sequence[PackageLicense],
    exceptions: Sequence[LicenseException],
    patterns: Sequence[str] = ACCEPTED_PATTERNS,
) -> list[Violation]:
    violations: list[Violation] = []
    for package in packages:
        if find_exception(package, exceptions) is not None:
            continue
        if mentions_copyleft(package.license):
            violations.append(Violation(package.name, package.license, "mentions a GPL or AGPL license"))
        elif not is_accepted(package.license, patterns):
            violations.append(Violation(package.name, package.license, "license is not in the accepted list"))
    return violations


def load_exceptions(path: Path) -> list[LicenseException]:
    document = tomllib.loads(path.read_text(encoding="utf-8"))
    return [
        LicenseException(entry["package"], entry["license"], entry["reason"], entry.get("group"))
        for entry in document.get("exception", [])
    ]


def read_lock(path: Path) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def dependency_graph(lock: Mapping[str, Any]) -> dict[str, set[str]]:
    graph: dict[str, set[str]] = {}
    for entry in lock["package"]:
        names = graph.setdefault(normalize_name(entry["name"]), set())
        names.update(normalize_name(item["name"]) for item in entry.get("dependencies", []))
        for optional in entry.get("optional-dependencies", {}).values():
            names.update(normalize_name(item["name"]) for item in optional)
    return graph


def reachable(roots: Iterable[str], graph: Mapping[str, set[str]]) -> set[str]:
    seen: set[str] = set()
    pending = list(roots)
    while pending:
        name = pending.pop()
        if name not in seen:
            seen.add(name)
            pending.extend(graph.get(name, ()))
    return seen


def find_outside_group(lock: Mapping[str, Any], group: str, packages: Iterable[str]) -> list[str]:
    root = next(entry for entry in lock["package"] if entry["name"] == ROOT_PACKAGE)
    groups = {
        name: [normalize_name(item["name"]) for item in items]
        for name, items in root.get("dev-dependencies", {}).items()
    }
    if group not in groups:
        return [f"the lock has no group {group}"]
    graph = dependency_graph(lock)
    inside = reachable(groups[group], graph)
    runtime = [normalize_name(item["name"]) for item in root.get("dependencies", [])]
    outside = reachable(
        [*runtime, *(name for other, names in groups.items() if other != group for name in names)], graph
    )
    problems: list[str] = []
    for package in sorted({normalize_name(name) for name in packages}):
        if package not in inside:
            problems.append(f"{package} is not reachable from the {group} group")
        elif package in outside:
            problems.append(f"{package} is also reachable outside the {group} group")
    return problems


def installed_packages() -> list[PackageLicense]:
    completed = subprocess.run(
        [sys.executable, "-m", "piplicenses", "--from=mixed", "--format=json"],
        capture_output=True,
        text=True,
        check=True,
    )
    return [PackageLicense(item["Name"], item["Version"], item["License"]) for item in json.loads(completed.stdout)]


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Checks dependency licenses against ADR 0003")
    parser.add_argument("--exceptions", type=Path, default=DEFAULT_EXCEPTIONS)
    options = parser.parse_args(arguments)
    violations = check_packages(installed_packages(), load_exceptions(options.exceptions))
    for violation in violations:
        print(f"{violation.package}: {violation.cause}: {violation.license!r}", file=sys.stderr)
    if violations:
        print(f"{len(violations)} dependency license problem(s)", file=sys.stderr)
        return 1
    print("all dependency licenses are accepted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
