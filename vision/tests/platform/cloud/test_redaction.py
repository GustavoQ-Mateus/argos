import pytest
from tests.platform.cloud.support import ACCOUNT, INSTANCE_ID

from argos.platform.cloud.errors import CloudError
from argos.platform.cloud.redaction import redact


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (f"arn:aws:iam::{ACCOUNT}:user/example", "arn:aws:iam::********1234:user/example"),
        (f"account {ACCOUNT}.", "account ********1234."),
        ("key AKIAIOSFODNN7EXAMPLE used", "key <access-key> used"),
        (f"instance {INSTANCE_ID} stopped", "instance i-****abcd stopped"),
        ("in sg-0000000000000abcd and vpc-0000abcd", "in sg-****abcd and vpc-****abcd"),
        ("from 203.0.113.10 port", "from <ip> port"),
        ("notify someone@example.com now", "notify <email> now"),
    ],
)
def test_sensitive_values_are_masked(text: str, expected: str) -> None:
    assert redact(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "sha256 ab123456789012cd",
        "bucket argos-session-20261219210000000000000001",
        "terraform 1.17.3 at 2026-12-19T21:00:00Z",
    ],
)
def test_hashes_versions_and_dates_are_left_alone(text: str) -> None:
    assert redact(text) == text


def test_errors_are_masked_when_they_are_created() -> None:
    error = CloudError("aws_failed", f"denied for arn:aws:iam::{ACCOUNT}:user/example")

    assert ACCOUNT not in error.message
    assert ACCOUNT not in str(error)
