from __future__ import annotations

from typing import Awaitable, Callable

from nicegui import ui
from nicegui.events import UploadEventArguments

from ..backend import backend_client
from ..config import MAX_UPLOAD_HISTORY
from ..state import BatchSessionState


async def _handle_upload(
    event: UploadEventArguments,
    state: BatchSessionState,
    ensure_batch: Callable[[], Awaitable[str]],
    status_table: "UploadStatusTable",
) -> None:
    if not event.content:
        return
    filename = event.name or "unnamed"
    state.record_upload_start(filename)
    status_table.update_rows(state.uploads)
    try:
        batch_id = await ensure_batch()
        await backend_client.upload_bytes(
            batch_id,
            filename=filename,
            content_type=event.type,
            data=event.content.read() if hasattr(event.content, "read") else event.content,
        )
        state.record_upload_success(filename)
    except Exception as exc:  # noqa: BLE001
        state.record_upload_error(filename, str(exc))
    finally:
        state.trim_upload_history(MAX_UPLOAD_HISTORY)
        status_table.update_rows(state.uploads)


def render_upload_panel(state: BatchSessionState, ensure_batch: Callable[[], Awaitable[str]]):
    with ui.card().classes("w-full min-w-0 bg-slate-900/60 border border-slate-800 text-slate-100"):
        ui.label("Upload Documents").classes("text-lg font-semibold")
        ui.label("Drag & drop files below or click to browse.").classes("text-sm text-slate-400")
        upload_table = UploadStatusTable(state)

        async def handle_upload_event(event: UploadEventArguments) -> None:
            await _handle_upload(event, state, ensure_batch, upload_table)

        uploader = ui.upload(
            multiple=True,
            label="Select documents",
            auto_upload=True,
            on_upload=handle_upload_event,
        ).classes("w-full mt-4 border border-dashed border-slate-700 rounded-lg")
        uploader.props("flat bordered")
        ui.label(
            "Allowed: PDF, DOCX, TXT, HTML, Markdown (max 10 files per batch)."
        ).classes("text-xs text-slate-500 mt-2")
        upload_table.render()


class UploadStatusTable:
    def __init__(self, state: BatchSessionState) -> None:
        self._state = state
        self._table: ui.table | None = None

    def render(self) -> None:
        columns = [
            {"name": "name", "label": "Filename", "field": "name", "align": "left"},
            {"name": "status", "label": "Status", "field": "status", "align": "left"},
            {"name": "error", "label": "Error", "field": "error", "align": "left"},
        ]
        rows = [item.__dict__ for item in self._state.uploads]
        self._table = (
            ui.table(columns=columns, rows=rows)
            .props("row-key=name square dense wrap-cells")
            .classes("max-w-full")
        )
        self._table.classes("w-full text-sm text-slate-200")

    def update_rows(self, uploads):
        if self._table is None:
            return
        self._table.rows = [item.__dict__ for item in uploads]
        self._table.update()
