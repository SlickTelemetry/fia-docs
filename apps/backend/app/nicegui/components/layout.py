from __future__ import annotations

from nicegui import Client, ui

from ..backend import backend_client
from ..state import BatchSessionState
from ..tasks import ProgressSubscription
from .documents import render_documents_panel
from .progress import render_progress_panel
from .recent_activity import render_recent_activity
from .schemas import render_schema_panel
from .server_docs import render_server_documents
from .uploads import render_upload_panel


def register_page():
    @ui.page("/")
    async def dashboard(client: Client):  # noqa: ANN202
        state = BatchSessionState()
        progress_subscription = ProgressSubscription(backend_client.progress_manager, state)

        async def ensure_batch_id() -> str:
            previous = state.batch_id
            batch_id = await state.ensure_batch(backend_client.create_batch)
            if batch_id != previous:
                progress_subscription.start(batch_id)
            return batch_id

        @client.on_disconnect
        async def _cleanup() -> None:  # noqa: N803
            progress_subscription.stop()

        with ui.column().classes("min-h-screen bg-slate-950 text-slate-100 w-full"):
            with ui.column().classes("px-6 py-6 border-b border-slate-800"):
                ui.label("AI Document Intelligence").classes("text-2xl font-semibold")
                ui.label(
                    "Upload documents, monitor progress, and curate schemas from a single console."
                ).classes("text-sm text-slate-400")
            with ui.row().classes(
                "w-full gap-4 px-6 pb-8 flex-wrap lg:flex-nowrap items-start min-h-0"
            ):
                with ui.column().classes("w-full lg:w-72 min-w-0 gap-4"):
                    render_server_documents(state, ensure_batch_id)
                with ui.column().classes("flex-1 w-full min-w-0 gap-4"):
                    render_upload_panel(state, ensure_batch_id)
                    render_documents_panel(state, ensure_batch_id)
                    render_progress_panel(state)
                    render_schema_panel(state, ensure_batch_id)
                with ui.column().classes("w-full lg:w-80 min-w-0"):
                    render_recent_activity(state)
