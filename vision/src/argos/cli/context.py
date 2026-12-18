from typing import cast

import typer

from argos.platform.config import Settings


def settings_of(context: typer.Context) -> Settings:
    return cast(Settings, context.obj)
