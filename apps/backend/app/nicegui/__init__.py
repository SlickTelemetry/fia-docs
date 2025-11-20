from __future__ import annotations

from fastapi import FastAPI
from nicegui import ui

from ..core.config import Settings
from .components.layout import register_page


def init_nicegui(app: FastAPI, settings: Settings) -> None:
    if not settings.enable_nicegui:
        return
    register_page()
    base_path = settings.nicegui_base_path.strip() or "/ui"
    mount_path = base_path if base_path.startswith("/") else f"/{base_path}"
    ui.run_with(
        app,
        title=app.title,
        dark=True,
        mount_path=mount_path,
        show_welcome_message=False,
    )
