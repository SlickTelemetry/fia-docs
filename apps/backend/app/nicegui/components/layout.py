from __future__ import annotations

from nicegui import Client, ui

from ..backend import backend_client
from ..state import BatchSessionState
from ..tasks import ProgressSubscription
from .documents import render_documents_panel
from .extraction_config import render_extraction_config
from .extraction_results import render_extraction_results_panel
from .fia_schemas import render_fia_schema_browser
from .progress import render_progress_panel
from .prompt_editor import render_prompt_editor
from .recent_activity import render_recent_activity
from .schemas import render_schema_panel
from .server_docs import render_server_documents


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
            # Header
            with ui.column().classes("px-6 py-6 border-b border-slate-800"):
                ui.label("AI Document Intelligence").classes("text-2xl font-semibold")
                ui.label(
                    "Monitor progress and curate schemas from a single console."
                ).classes("text-sm text-slate-400")

            # Prompt editor - full width at top
            with ui.column().classes("w-full px-6 pt-6"):
                with ui.expansion(
                    "Configure AI Prompts",
                    icon="tune",
                ).classes("w-full bg-slate-900/40 border border-slate-800 rounded"):
                    render_prompt_editor()

            # Extraction settings - full width
            with ui.column().classes("w-full px-6 pt-4"):
                with ui.expansion(
                    "Extraction Settings",
                    icon="settings",
                ).classes("w-full bg-slate-900/40 border border-slate-800 rounded"):
                    render_extraction_config(state, ensure_batch_id)

            # Document summaries - full width
            with ui.column().classes("w-full px-6 pt-4"):
                render_documents_panel(state, ensure_batch_id)

            # Three-column layout for remaining panels
            with ui.row().classes(
                "w-full gap-4 px-6 pb-8 pt-4 flex-wrap lg:flex-nowrap items-start min-h-0"
            ):
                with ui.column().classes("w-full lg:w-72 min-w-0 gap-4"):
                    render_server_documents(state, ensure_batch_id)
                with ui.column().classes("flex-1 w-full min-w-0 gap-4"):
                    render_progress_panel(state)
                    render_schema_panel(state, ensure_batch_id)
                    render_fia_schema_browser()
                with ui.column().classes("w-full lg:w-80 min-w-0 gap-4"):
                    render_recent_activity(state)
                    render_extraction_results_panel(state)
