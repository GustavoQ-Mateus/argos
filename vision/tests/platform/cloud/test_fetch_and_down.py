from collections.abc import Sequence
from pathlib import Path

import pytest
from tests.platform.cloud.support import SESSION_BUCKET, SESSION_FOLDER, FakeCloud, FakeObject

from argos.platform.cloud.errors import CloudError
from argos.platform.cloud.service import CloudContext, FileProblem, down, fetch
from argos.platform.manifest.store import read_manifest

FILES = {
    "bundle/bundle.zip": b"input",
    "results/done.json": b'{"status": "ok"}',
    "results/smoke/frame.png": b"image",
    "logs/machine.log": b"log",
}


def session_folder(context: CloudContext) -> Path:
    return context.data_dir / "carla-probe" / SESSION_FOLDER


def no_loss(problems: Sequence[FileProblem]) -> bool:
    raise AssertionError("nothing should be lost")


def reasons(problems: Sequence[FileProblem]) -> dict[str, str]:
    return {problem.name: problem.reason for problem in problems}


def test_fetch_downloads_results_and_logs_and_registers_only_results(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.add_session(FILES)

    report = fetch(context)

    assert report.files == 3
    assert report.problems == ()
    assert (session_folder(context) / "results" / "smoke" / "frame.png").read_bytes() == b"image"
    assert not (session_folder(context) / "bundle").exists()
    entries = read_manifest(context.manifest_path).files
    assert sorted(entry.path for entry in entries) == [
        f"carla-probe/{SESSION_FOLDER}/results/done.json",
        f"carla-probe/{SESSION_FOLDER}/results/smoke/frame.png",
    ]
    assert {entry.license for entry in entries} == {"CC-BY"}


def test_the_local_folder_is_named_by_the_creation_time_and_not_by_the_bucket_name(
    cloud: FakeCloud, context: CloudContext
) -> None:
    cloud.add_session(FILES)

    fetch(context)

    assert [folder.name for folder in (context.data_dir / "carla-probe").iterdir()] == [SESSION_FOLDER]
    assert SESSION_BUCKET.removeprefix("argos-session-") not in str(context.data_dir.rglob("*"))


def test_fetch_twice_changes_nothing(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.add_session(FILES)
    fetch(context)

    report = fetch(context)

    assert report.problems == ()
    assert len(read_manifest(context.manifest_path).files) == 2


def test_fetch_reports_a_file_whose_hash_does_not_match(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.add_session(FILES)
    cloud.buckets[SESSION_BUCKET]["results/smoke/frame.png"] = FakeObject(b"image", "0" * 64)

    report = fetch(context)

    assert reasons(report.problems) == {"results/smoke/frame.png": "different_hash"}
    assert "frame.png" not in " ".join(entry.path for entry in read_manifest(context.manifest_path).files)


def test_fetch_leaves_the_scenario_files_for_the_scenario_registry_to_register(
    cloud: FakeCloud, context: CloudContext
) -> None:
    cloud.add_session({**FILES, "results/scenarios/val01/report.json": b"{}"})

    report = fetch(context)

    assert report.files == 4
    assert (session_folder(context) / "results" / "scenarios" / "val01" / "report.json").is_file()
    assert "scenarios" not in " ".join(entry.path for entry in read_manifest(context.manifest_path).files)


@pytest.mark.parametrize("key", ["results/../../escape", "/results/absolute", "results\\back", "c:/results"])
def test_fetch_refuses_a_key_that_would_leave_the_session_folder(
    cloud: FakeCloud, context: CloudContext, key: str
) -> None:
    cloud.add_session({key: b"x"})

    with pytest.raises(CloudError) as error:
        fetch(context)

    assert error.value.code == "unsafe_object_name"


def test_down_refuses_when_a_file_was_not_downloaded(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.add_session(FILES)

    report = down(context, force=False, confirm_loss=no_loss)

    assert not report.destroyed
    assert reasons(report.problems)["results/smoke/frame.png"] == "not_downloaded"
    assert "destroy" not in cloud.terraform_commands()


def test_down_refuses_when_a_local_file_has_another_hash(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.add_session(FILES)
    fetch(context)
    (session_folder(context) / "results" / "smoke" / "frame.png").write_bytes(b"edited")

    report = down(context, force=False, confirm_loss=no_loss)

    assert not report.destroyed
    assert reasons(report.problems) == {"results/smoke/frame.png": "different_hash"}
    assert "destroy" not in cloud.terraform_commands()


def test_down_refuses_a_file_without_a_recorded_hash(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.add_session(FILES)
    fetch(context)
    cloud.buckets[SESSION_BUCKET]["results/extra"] = FakeObject(b"x", None)

    report = down(context, force=False, confirm_loss=no_loss)

    assert reasons(report.problems) == {"results/extra": "no_recorded_hash"}
    assert not report.destroyed


def test_down_refuses_while_the_machine_is_still_working(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.add_session({"logs/machine.log": b"log"}, state="running")
    fetch(context)

    report = down(context, force=False, confirm_loss=no_loss)

    assert not report.destroyed
    assert reasons(report.problems) == {"machine": "still_working"}


@pytest.mark.parametrize("state", ["terminated", "shutting-down"])
def test_down_destroys_when_everything_was_downloaded_and_the_machine_is_gone(
    cloud: FakeCloud, context: CloudContext, state: str
) -> None:
    cloud.add_session({"logs/machine.log": b"log", "results/done.json": b'{"status": "ok"}'}, state=state)
    fetch(context)

    report = down(context, force=False, confirm_loss=no_loss)

    assert report.destroyed
    assert SESSION_BUCKET not in cloud.buckets


def test_down_destroys_a_running_machine_that_finished_its_work(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.add_session(FILES, state="running")
    fetch(context)

    report = down(context, force=False, confirm_loss=no_loss)

    assert report.destroyed
    assert cloud.terraform_commands() == ["init", "destroy"]


def test_forced_down_lists_what_will_be_lost_and_needs_a_new_confirmation(
    cloud: FakeCloud, context: CloudContext
) -> None:
    cloud.add_session(FILES)
    shown: list[Sequence[FileProblem]] = []

    def refuse(problems: Sequence[FileProblem]) -> bool:
        shown.append(problems)
        return False

    report = down(context, force=True, confirm_loss=refuse)

    assert not report.destroyed
    assert "results/smoke/frame.png" in reasons(shown[0])
    assert "destroy" not in cloud.terraform_commands()


def test_forced_down_destroys_after_confirmation(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.add_session(FILES)

    report = down(context, force=True, confirm_loss=lambda problems: True)

    assert report.destroyed
    assert SESSION_BUCKET not in cloud.buckets


def test_down_without_a_session_bucket_still_destroys_partial_resources(
    cloud: FakeCloud, context: CloudContext
) -> None:
    report = down(context, force=False, confirm_loss=no_loss)

    assert report.destroyed
    assert "destroy" in cloud.terraform_commands()


@pytest.mark.parametrize(
    ("files", "reason"),
    [
        ({**FILES, "results/done.json": b'{"status": "failed"}'}, "session_failed"),
        ({**FILES, "results/done.json": b"cut in the midd"}, "session_failed"),
        ({**FILES, "results/done.json": b"[]"}, "session_failed"),
        ({"logs/machine.log": b"log"}, "session_did_not_finish"),
    ],
)
def test_a_session_that_failed_is_told_by_fetch_and_stops_down_until_confirmed(
    cloud: FakeCloud, context: CloudContext, files: dict[str, bytes], reason: str
) -> None:
    cloud.add_session(files, state="terminated")

    fetched = fetch(context)
    refused = down(context, force=False, confirm_loss=no_loss)

    assert reasons(fetched.problems) == {"results/done.json": reason}
    assert reasons(refused.problems) == {"results/done.json": reason}
    assert not refused.destroyed
    assert "destroy" not in cloud.terraform_commands()
    assert down(context, force=True, confirm_loss=lambda problems: True).destroyed


def test_fetch_says_the_machine_is_still_working_and_down_does_not_repeat_it(
    cloud: FakeCloud, context: CloudContext
) -> None:
    cloud.add_session({"logs/machine.log": b"log"}, state="running")

    fetched = fetch(context)
    refused = down(context, force=False, confirm_loss=no_loss)

    assert reasons(fetched.problems) == {"machine": "still_working"}
    assert [(item.name, item.reason) for item in refused.problems] == [("machine", "still_working")]


def test_a_done_file_that_was_not_downloaded_is_reported_once(cloud: FakeCloud, context: CloudContext) -> None:
    cloud.add_session({"results/done.json": b'{"status": "failed"}'})

    refused = down(context, force=False, confirm_loss=no_loss)

    assert [(item.name, item.reason) for item in refused.problems] == [("results/done.json", "not_downloaded")]
