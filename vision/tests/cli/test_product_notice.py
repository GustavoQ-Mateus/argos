import json
from pathlib import Path

from typer.testing import CliRunner

from argos.cli import notice
from argos.cli.main import app
from argos.cli.notice import LANGUAGES, PRODUCT_NOTICE, message

runner = CliRunner()
CLI_SOURCES = Path(notice.__file__).parent
MESSAGES = CLI_SOURCES / "messages"
PROCESS_ARGUMENTS = ["process", "video.webm", "--camera", "cam", "--detector", "medium", "--tracker", "ocsort"]


def test_every_language_file_has_the_same_keys_and_a_notice_in_its_own_language() -> None:
    keys = {
        language: set(json.loads((MESSAGES / f"{language}.json").read_text(encoding="utf-8"))) for language in LANGUAGES
    }

    assert keys["pt-BR"] == keys["en"]
    assert PRODUCT_NOTICE in keys["en"]
    assert "Não use" in message("pt-BR", PRODUCT_NOTICE)
    assert "Do not use" in message("en", PRODUCT_NOTICE)


def test_the_notice_text_lives_only_in_the_translation_files() -> None:
    texts = [message(language, PRODUCT_NOTICE) for language in LANGUAGES]
    sources = [path.read_text(encoding="utf-8") for path in CLI_SOURCES.rglob("*.py")]

    assert not any(text in source for text in texts for source in sources)


def test_the_process_command_shows_the_notice_in_both_languages_on_the_error_stream() -> None:
    result = runner.invoke(app, [*PROCESS_ARGUMENTS, "--precision", "int8"])

    for language in LANGUAGES:
        assert message(language, PRODUCT_NOTICE) in result.stderr
    assert message("en", PRODUCT_NOTICE) not in result.stdout
