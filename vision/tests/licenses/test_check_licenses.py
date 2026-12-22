from importlib.metadata import distributions
from pathlib import Path

import pytest
from tools.check_licenses import (
    DEFAULT_EXCEPTIONS,
    LicenseException,
    PackageLicense,
    check_packages,
    is_accepted,
    load_exceptions,
    main,
    normalize_name,
)


def package(license_text: str, name: str = "example") -> PackageLicense:
    return PackageLicense(name, "1.0", license_text)


def installed_packages_that_have_an_exception() -> set[str]:
    installed = {normalize_name(distribution.metadata["Name"]) for distribution in distributions()}
    return {normalize_name(item.package) for item in load_exceptions(DEFAULT_EXCEPTIONS)} & installed


@pytest.mark.parametrize(
    "license_text",
    [
        "MIT",
        "MIT License",
        "BSD License",
        "BSD-3-Clause",
        "BSD 2-Clause License",
        "Apache-2.0",
        "Apache Software License",
        "Apache Software License; Apache-2.0",
        "Apache-2.0 OR BSD-3-Clause",
        "ISC License (ISCL)",
        "Zlib",
        "PSF-2.0",
        "Python Software Foundation License",
        "MPL-2.0",
        "Mozilla Public License 2.0 (MPL 2.0)",
        "LGPL-3.0-or-later",
        "BSD-3-Clause AND MIT",
    ],
)
def test_licenses_of_the_accepted_list_pass(license_text: str) -> None:
    assert check_packages([package(license_text)], []) == []


@pytest.mark.parametrize(
    "license_text",
    [
        "GPL-3.0-or-later",
        "GNU General Public License v3 (GPLv3)",
        "AGPL-3.0-only",
        "GNU Affero General Public License v3",
        "UNKNOWN",
        "Proprietary",
        "Commercial",
        "Creative Commons Attribution-NonCommercial 4.0",
        "MIT AND GPL-2.0-only",
        "MIT OR GPL-2.0-only",
        "GNU General Public License v3 (GPLv3); MIT License",
        "MIT; AGPL-3.0-only",
        "",
    ],
)
def test_license_outside_the_list_makes_the_check_fail(license_text: str) -> None:
    violations = check_packages([package(license_text, "culprit")], [])

    assert [violation.package for violation in violations] == ["culprit"]


def test_long_free_text_never_counts_as_an_accepted_license() -> None:
    text = "x" * 130 + " or MIT"

    assert is_accepted(text) is False
    assert [violation.package for violation in check_packages([package(text, "culprit")], [])] == ["culprit"]


def test_a_reduced_list_rejects_what_the_full_list_accepts() -> None:
    reduced = (r"mit",)

    assert is_accepted("BSD License") is True
    assert is_accepted("BSD License", reduced) is False
    assert check_packages([package("BSD License", "culprit")], [], reduced)[0].package == "culprit"
    assert check_packages([package("MIT")], [], reduced) == []


def test_an_exception_covers_the_package_and_license_it_names() -> None:
    exception = LicenseException("Example_Pkg", "ZPL 2.1", "reason")

    assert check_packages([package("ZPL 2.1", "example-pkg")], [exception]) == []


def test_an_exception_stops_working_when_the_license_changes() -> None:
    exception = LicenseException("example", "ZPL 2.1", "reason")

    violations = check_packages([package("GPL-3.0-only", "example")], [exception])

    assert [violation.package for violation in violations] == ["example"]


def test_an_exception_for_another_package_does_not_cover_this_one() -> None:
    exception = LicenseException("other", "ZPL 2.1", "reason")

    assert len(check_packages([package("ZPL 2.1", "example")], [exception])) == 1


def test_an_exception_for_a_package_that_is_not_installed_is_not_an_error() -> None:
    exception = LicenseException("absent", "ZPL 2.1", "reason")

    assert check_packages([package("MIT")], [exception]) == []


def test_long_license_text_is_matched_by_its_beginning_with_whitespace_collapsed() -> None:
    text = "License agreement\n for   matplotlib " + "x" * 400
    exception = LicenseException("example", "License agreement for matplotlib " + "x" * 400, "reason")

    assert check_packages([package(text)], [exception]) == []


def test_versioned_exceptions_all_have_package_license_and_reason() -> None:
    exceptions = load_exceptions(DEFAULT_EXCEPTIONS)

    assert exceptions
    assert all(item.package and item.license and item.reason for item in exceptions)
    assert not any("GPL" in item.license.upper() and "WITH" not in item.reason.upper() for item in exceptions)


def test_installed_dependencies_pass_with_the_versioned_exceptions(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    assert "accepted" in capsys.readouterr().out


def test_installed_dependencies_fail_without_the_exceptions_and_the_package_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    empty = tmp_path / "none.toml"
    empty.write_text("", encoding="utf-8")

    assert main(["--exceptions", str(empty)]) == 1
    lines = capsys.readouterr().err.splitlines()
    reported = {normalize_name(line.split(":")[0]) for line in lines if ": " in line}
    assert {"cffi", "huey", "matplotlib", "numpy", "pillow", "scipy", "skops"} <= reported
    assert reported == installed_packages_that_have_an_exception()
