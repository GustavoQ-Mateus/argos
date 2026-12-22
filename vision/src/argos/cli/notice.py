import json
from importlib.resources import files

import typer

LANGUAGES = ("pt-BR", "en")
PRODUCT_NOTICE = "product_notice"


def message(language: str, key: str) -> str:
    text = files("argos.cli.messages").joinpath(f"{language}.json").read_text(encoding="utf-8")
    return str(json.loads(text)[key])


def show_product_notice() -> None:
    for language in LANGUAGES:
        typer.echo(message(language, PRODUCT_NOTICE), err=True)
