from __future__ import annotations

from fastapi import FastAPI
from nicegui import ui
from nicegui.elements.timer import Timer

from ..core.config import Settings
from .components.layout import register_page


def _patch_timer_cleanup() -> None:
    """Guard timer cleanup against double-removal errors from NiceGUI."""
    original_cleanup = getattr(Timer, "_cleanup", None)

    def _safe_cleanup(self: Timer) -> None:  # type: ignore[override]
        self.callback = None
        if self.client._deleted:  # pylint: disable=protected-access
            return
        try:
            parent_slot = getattr(self, "parent_slot", None)
            parent = getattr(parent_slot, "parent", None)
            if parent:
                try:
                    parent.remove(self)
                except ValueError:
                    # Element already removed; ignore
                    pass
        except Exception as exc:  # pragma: no cover - defensive guard
            # If something unexpected happens, fall back to original behavior if it exists
            if callable(original_cleanup):
                original_cleanup(self)
            else:
                raise exc

    Timer._cleanup = _safe_cleanup  # type: ignore[assignment]


def init_nicegui(app: FastAPI, settings: Settings) -> None:
    if not settings.enable_nicegui:
        return
    _patch_timer_cleanup()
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
