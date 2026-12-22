import re

from argos.platform.config import REPOSITORY_ROOT

WORKFLOWS = sorted((REPOSITORY_ROOT / ".github" / "workflows").glob("*.yml"))
REQUIRED_JOB_IDS = {"lint-test", "segredos", "vulnerabilidades", "codeql-python", "codeql-actions", "terraform"}
RELEASE_JOB_ID = "release"
JOB_HEADER = re.compile(r"^  ([a-z0-9-]+):\s*$", re.MULTILINE)


def jobs_of(text: str) -> dict[str, str]:
    body = text.split("\njobs:\n", 1)[1]
    headers = list(JOB_HEADER.finditer(body))
    ends = [header.start() for header in headers[1:]] + [len(body)]
    return {header.group(1): body[header.end() : end] for header, end in zip(headers, ends, strict=True)}


def all_jobs() -> dict[str, str]:
    return {job_id: block for path in WORKFLOWS for job_id, block in jobs_of(path.read_text(encoding="utf-8")).items()}


def test_there_are_workflows() -> None:
    assert {path.name for path in WORKFLOWS} == {"ci-python.yml", "ci-terraform.yml", "release.yml", "seguranca.yml"}


def test_no_action_is_used_only_by_tag() -> None:
    for path in WORKFLOWS:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith(("- uses:", "uses:")):
                assert re.search(r"@[0-9a-f]{40}( #.*)?$", line), f"{path.name}: {line.strip()}"


def test_container_images_are_pinned_by_digest() -> None:
    for path in WORKFLOWS:
        for line in path.read_text(encoding="utf-8").splitlines():
            if "docker run" in line:
                assert re.search(r"@sha256:[0-9a-f]{64}", line), f"{path.name}: {line.strip()}"


def test_nothing_runs_with_the_privileges_of_the_target_repository_for_pull_requests() -> None:
    for path in WORKFLOWS:
        assert "pull_request_target" not in path.read_text(encoding="utf-8")


def test_required_jobs_exist_with_their_id_as_the_check_name() -> None:
    jobs = all_jobs()

    assert jobs.keys() >= REQUIRED_JOB_IDS
    for job_id, block in jobs.items():
        assert not re.search(r"^    name:", block, re.MULTILINE), job_id


def test_every_job_has_a_timeout_and_its_own_minimal_permissions() -> None:
    for job_id, block in all_jobs().items():
        assert "timeout-minutes:" in block, job_id
        contents = "write" if job_id == RELEASE_JOB_ID else "read"
        assert re.search(rf"^    permissions:\n      contents: {contents}$", block, re.MULTILINE), job_id


def test_the_job_that_writes_in_the_repository_runs_only_for_a_version_tag() -> None:
    text = (REPOSITORY_ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")

    assert '\non:\n  push:\n    tags: ["v*.*.*"]\n\npermissions: {}\n' in text


def test_security_events_write_is_given_only_to_the_codeql_jobs() -> None:
    for job_id, block in all_jobs().items():
        assert ("security-events: write" in block) == job_id.startswith("codeql-"), job_id


def test_workflows_have_no_default_permissions_and_no_stored_credentials() -> None:
    for path in WORKFLOWS:
        text = path.read_text(encoding="utf-8")
        assert re.search(r"^permissions: \{\}$", text, re.MULTILINE), path.name
        assert text.count("actions/checkout@") == text.count("persist-credentials: false"), path.name


def test_the_python_job_runs_every_check_of_the_verification() -> None:
    text = (REPOSITORY_ROOT / ".github" / "workflows" / "ci-python.yml").read_text(encoding="utf-8")

    for command in (
        "uv sync --locked",
        "uv run ruff format --check .",
        "uv run ruff check .",
        "uv run pyright",
        "uv run pytest --cov",
        "uv run python tools/check_licenses.py",
        '"$RUNNER_TEMP/buf" lint',
        '"$RUNNER_TEMP/buf" format --diff --exit-code',
        '"$RUNNER_TEMP/buf" breaking --against',
    ):
        assert command in text


def test_the_downloaded_buf_is_checked_against_a_pinned_hash() -> None:
    text = (REPOSITORY_ROOT / ".github" / "workflows" / "ci-python.yml").read_text(encoding="utf-8")

    assert re.search(r'echo "[0-9a-f]{64}  \$RUNNER_TEMP/buf" \| sha256sum --check -', text)
