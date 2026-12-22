import tkinter
from collections.abc import Iterator
from pathlib import Path

import pytest
from google.protobuf import json_format
from typer.testing import CliRunner

from argos.cli import play_command
from argos.cli.main import app
from argos.cli.notice import LANGUAGES, PRODUCT_NOTICE, message
from argos.cli.player.frames import FrameQueue
from argos.cli.player.photo import Photo
from argos.cli.player.selection import Selection
from argos.contract.vision.v1 import vision_pb2
from argos.vision.adapters.ffmpeg_reader import VideoProperties
from argos.vision.domain.video import Frame

runner = CliRunner()
VIDEO = "scenarios/val01/video.webm"


class FakeReader:
    def __init__(self, properties: VideoProperties) -> None:
        self.opened: list[tuple[Path, tuple[int, int]]] = []
        self._properties = properties

    def properties(self, video: Path) -> VideoProperties:
        return self._properties

    def frames(self, video: Path, size: tuple[int, int]) -> Iterator[Frame]:
        self.opened.append((video, size))
        return iter(())


class Window:
    def __init__(self) -> None:
        self.calls: list[tuple[Selection, str, tuple[int, int], FrameQueue, Photo | None]] = []

    def __call__(
        self, selection: Selection, language: str, size: tuple[int, int], frames: FrameQueue, photo: Photo | None
    ) -> None:
        self.calls.append((selection, language, size, frames, photo))


@pytest.fixture
def reader(monkeypatch: pytest.MonkeyPatch) -> FakeReader:
    fake = FakeReader(VideoProperties(1920, 1080, 10.0, 60.0))

    def load(data_dir: Path) -> FakeReader:
        return fake

    monkeypatch.setattr(play_command, "load_reader", load)
    return fake


@pytest.fixture
def window(monkeypatch: pytest.MonkeyPatch) -> Window:
    fake = Window()
    monkeypatch.setattr(play_command, "run_window", fake)
    return fake


def result_file(project: Path, path: str = VIDEO) -> Path:
    candidates = [
        vision_pb2.Candidate(
            passage=vision_pb2.Passage(passage_id=f"cam0-p{position}", camera_id="cam0"), position=position
        )
        for position in (1, 2)
    ]
    result = vision_pb2.SearchResult(
        contract_version="argos.vision.v1",
        videos=[vision_pb2.VideoInfo(camera_id="cam0", path=path, frames_per_second=10.0, width=1920, height=1080)],
        candidates=candidates,
    )
    target = project / "result.json"
    target.write_text(json_format.MessageToJson(result), encoding="utf-8")
    return target


def video_in_data(project: Path, path: str = VIDEO) -> Path:
    target = project / "data" / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"video")
    return target


def test_the_chosen_candidate_is_played_in_a_window_with_the_video_decoded_at_the_size_it_is_shown(
    project: Path, reader: FakeReader, window: Window
) -> None:
    stored = video_in_data(project)
    arguments = ["play", str(result_file(project)), "--candidate", "2", "--language", "en"]

    result = runner.invoke(app, arguments)

    assert result.exit_code == 0, result.stderr
    selection, language, size, _, _ = window.calls[0]
    assert (selection.passage_id, language, size) == ("cam0-p2", "en", (1920, 1080))
    assert reader.opened[-1] == (stored.resolve(), (1520, 855))


def test_a_smaller_width_keeps_the_format_of_the_window_and_of_the_video(
    project: Path, reader: FakeReader, window: Window
) -> None:
    video_in_data(project)

    runner.invoke(app, ["play", str(result_file(project)), "--width", "1600"])

    assert window.calls[0][2] == (1600, 900)
    assert reader.opened[-1][1] == (1266, 712)


def test_the_first_candidate_and_portuguese_are_the_defaults(project: Path, reader: FakeReader, window: Window) -> None:
    video_in_data(project)

    runner.invoke(app, ["play", str(result_file(project))])

    assert (window.calls[0][0].position, window.calls[0][1]) == (1, "pt-BR")


def test_a_video_given_by_hand_is_used_instead_of_the_one_in_the_data_folder(
    project: Path, reader: FakeReader, window: Window
) -> None:
    other = project / "somewhere.webm"
    other.write_bytes(b"video")

    result = runner.invoke(app, ["play", str(result_file(project, "other.webm")), "--video", str(other)])

    assert result.exit_code == 0, result.stderr
    assert reader.opened[-1][0] == other


def test_a_video_that_is_not_in_the_data_folder_stops_the_command_and_says_how_to_point_to_it(
    project: Path, reader: FakeReader, window: Window
) -> None:
    result = runner.invoke(app, ["play", str(result_file(project))])

    assert result.exit_code == 1
    assert "--video" in result.stderr
    assert window.calls == []


def test_a_path_in_the_result_that_leaves_the_data_folder_is_refused(
    project: Path, reader: FakeReader, window: Window
) -> None:
    (project / "secret.webm").write_bytes(b"video")

    result = runner.invoke(app, ["play", str(result_file(project, "../secret.webm"))])

    assert result.exit_code == 1
    assert reader.opened == []
    assert window.calls == []


@pytest.mark.parametrize(
    "properties", [VideoProperties(1280, 720, 10.0, 60.0), VideoProperties(1920, 1080, 30.0, 60.0)]
)
def test_a_video_that_is_not_the_one_the_result_was_made_for_is_refused(
    project: Path, monkeypatch: pytest.MonkeyPatch, window: Window, properties: VideoProperties
) -> None:
    def load(data_dir: Path) -> FakeReader:
        return FakeReader(properties)

    monkeypatch.setattr(play_command, "load_reader", load)
    video_in_data(project)

    result = runner.invoke(app, ["play", str(result_file(project))])

    assert result.exit_code == 1
    assert "not the one" in result.stderr
    assert window.calls == []


def test_a_result_file_that_is_not_there_stops_the_command(project: Path, reader: FakeReader, window: Window) -> None:
    result = runner.invoke(app, ["play", str(project / "nothing.json")])

    assert result.exit_code == 1
    assert window.calls == []


def test_the_notice_goes_to_the_error_stream(project: Path, reader: FakeReader, window: Window) -> None:
    video_in_data(project)

    result = runner.invoke(app, ["play", str(result_file(project))])

    for language in LANGUAGES:
        assert message(language, PRODUCT_NOTICE) in result.stderr
    assert result.stdout == ""


@pytest.mark.parametrize(
    "arguments", [["--language", "fr"], ["--candidate", "0"], ["--width", "100"], ["--width", "9000"]]
)
def test_an_option_outside_its_limits_is_refused_before_anything_opens(
    project: Path, reader: FakeReader, window: Window, arguments: list[str]
) -> None:
    video_in_data(project)

    result = runner.invoke(app, ["play", str(result_file(project)), *arguments])

    assert result.exit_code == 2
    assert reader.opened == []


class SmallScreen:
    def winfo_screenwidth(self) -> int:
        return 800

    def winfo_screenheight(self) -> int:
        return 600

    def destroy(self) -> None:
        return


def test_a_window_bigger_than_the_screen_stops_the_command_and_asks_for_a_smaller_width(
    project: Path, reader: FakeReader, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tkinter, "Tk", SmallScreen)
    video_in_data(project)

    result = runner.invoke(app, ["play", str(result_file(project))])

    assert result.exit_code == 1
    assert "smaller --width" in result.stderr
