"""NiceGUI component for configuring extraction mode."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Callable, Dict, Optional

from nicegui import ui
from sqlmodel import select

from ...models.database import session_scope
from ...models.entities import Batch, ExtractionMode
from ...models.schemas import EXTRACTION_MODE_DESCRIPTIONS
from ..state import BatchSessionState


EXTRACTION_MODE_INFO = {
    "heuristic": {
        "title": "Heuristic",
        "description": EXTRACTION_MODE_DESCRIPTIONS["heuristic"],
        "icon": "speed",
        "color": "blue",
    },
    "llm_only": {
        "title": "LLM Only",
        "description": EXTRACTION_MODE_DESCRIPTIONS["llm_only"],
        "icon": "psychology",
        "color": "purple",
    },
    "hybrid": {
        "title": "Hybrid",
        "description": EXTRACTION_MODE_DESCRIPTIONS["hybrid"],
        "icon": "merge_type",
        "color": "emerald",
    },
    "schema_aware": {
        "title": "Schema-Aware",
        "description": EXTRACTION_MODE_DESCRIPTIONS["schema_aware"],
        "icon": "schema",
        "color": "amber",
    },
}


def _get_batch_extraction_mode(batch_id: str) -> Optional[str]:
    """Get the current extraction mode for a batch."""
    try:
        with session_scope() as session:
            batch = session.exec(select(Batch).where(Batch.id == batch_id)).first()
            if batch and batch.extraction_mode:
                return batch.extraction_mode.value
    except Exception:
        pass
    return ExtractionMode.HYBRID.value


def _update_batch_extraction_mode(batch_id: str, mode: str) -> bool:
    """Update the extraction mode for a batch."""
    try:
        mode_enum = ExtractionMode(mode)
    except ValueError:
        return False

    try:
        with session_scope() as session:
            batch = session.exec(select(Batch).where(Batch.id == batch_id)).first()
            if not batch:
                return False
            batch.extraction_mode = mode_enum
            batch.updated_at = datetime.utcnow()
            session.add(batch)
        return True
    except Exception:
        return False


def render_extraction_config(state: BatchSessionState, ensure_batch: Callable[[], Any]):
    """Render the extraction configuration panel."""
    refs: Dict[str, Any] = {}
    current_mode = {"value": ExtractionMode.HYBRID.value}

    async def load_current_mode():
        """Load the current extraction mode from the batch."""
        batch_id = await ensure_batch()
        mode = _get_batch_extraction_mode(batch_id)
        current_mode["value"] = mode or ExtractionMode.HYBRID.value
        refresh_ui()

    def refresh_ui():
        """Update UI to reflect current mode."""
        mode = current_mode["value"]
        info = EXTRACTION_MODE_INFO.get(mode, {})

        # Update selected mode display
        if "selected_title" in refs:
            refs["selected_title"].set_text(info.get("title", mode))
        if "selected_desc" in refs:
            refs["selected_desc"].set_text(info.get("description", ""))

        # Update mode buttons
        for mode_key, btn in refs.get("mode_buttons", {}).items():
            if mode_key == mode:
                btn.classes(remove="bg-slate-800 border-slate-700", add="bg-emerald-500/20 border-emerald-500")
            else:
                btn.classes(remove="bg-emerald-500/20 border-emerald-500", add="bg-slate-800 border-slate-700")

    async def on_mode_select(new_mode: str):
        """Handle mode selection."""
        batch_id = await ensure_batch()
        if _update_batch_extraction_mode(batch_id, new_mode):
            current_mode["value"] = new_mode
            refresh_ui()
            ui.notify(f"Extraction mode set to {EXTRACTION_MODE_INFO[new_mode]['title']}", color="positive")
        else:
            ui.notify("Failed to update extraction mode", color="negative")

    # UI Layout
    with ui.card().classes("w-full bg-slate-900/60 border border-slate-800 text-slate-100"):
        # Header
        with ui.row().classes("items-center justify-between w-full mb-4"):
            with ui.row().classes("items-center gap-2"):
                ui.icon("tune").classes("text-emerald-400")
                ui.label("Extraction Mode").classes("text-lg font-semibold")
            with ui.row().classes("items-center gap-2"):
                ui.icon("info_outline").classes("text-slate-500 text-sm")
                ui.label("Configure before processing").classes("text-xs text-slate-500")

        # Current selection display
        with ui.card().classes("w-full bg-slate-800/50 border border-slate-700 mb-4"):
            with ui.row().classes("items-center gap-3 p-2"):
                ui.icon("check_circle").classes("text-emerald-400")
                with ui.column().classes("gap-0"):
                    refs["selected_title"] = ui.label("Hybrid").classes("text-sm font-medium")
                    refs["selected_desc"] = ui.label(
                        EXTRACTION_MODE_DESCRIPTIONS["hybrid"]
                    ).classes("text-xs text-slate-400")

        # Mode selection grid
        refs["mode_buttons"] = {}
        with ui.grid(columns=2).classes("w-full gap-3"):
            for mode_key, info in EXTRACTION_MODE_INFO.items():
                with ui.card().classes(
                    "cursor-pointer hover:border-emerald-500/50 transition-all bg-slate-800 border border-slate-700"
                ).on("click", lambda _, m=mode_key: on_mode_select(m)) as card:
                    refs["mode_buttons"][mode_key] = card
                    with ui.row().classes("items-start gap-3 p-1"):
                        ui.icon(info["icon"]).classes(f"text-{info['color']}-400 text-lg")
                        with ui.column().classes("gap-1 flex-1"):
                            ui.label(info["title"]).classes("text-sm font-medium")
                            ui.label(info["description"]).classes("text-xs text-slate-400 line-clamp-2")

        # Help section
        with ui.expansion("About Extraction Modes", icon="help_outline").classes("mt-4 text-sm"):
            ui.markdown("""
**Heuristic**: Uses fast column-matching to map schema fields to table columns.
Best for documents with consistent table structures.

**LLM Only**: Always uses the language model for extraction.
Slower but more accurate for complex or irregular documents.

**Hybrid** (Default): Tries heuristic first, falls back to LLM if confidence is low.
Good balance of speed and accuracy.

**Schema-Aware**: Uses predefined FIA document schemas to guide extraction.
Best for known FIA document types (classifications, decisions, etc.).
            """).classes("text-slate-400")

    # Initial load
    ui.timer(0.1, load_current_mode, once=True)
