from typing import Annotated

from fastapi import Depends, Request

from app.core.config import Settings


def get_app_settings(request: Request) -> Settings:
    """Settings the running app was created with (see ``create_app``)."""
    return request.app.state.settings


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
