"""Document summaries panel with modern card-based design."""
from __future__ import annotations

import asyncio
import json
from typing import Any, Awaitable, Callable, Dict, List, Optional

from nicegui import context, ui

from ...models.schemas import AgentOutputPayload
from ..backend import backend_client
from ..config import INTERVALS
from ..state import BatchSessionState, DocumentSummary


# Status configuration with colors and icons
STATUS_CONFIG = {
    "queued": {
        "label": "Queued",
        "color": "bg-slate-600",
        "text": "text-slate-300",
        "icon": "schedule",
    },
    "summarizing": {
        "label": "Summarizing",
        "color": "bg-blue-500",
        "text": "text-blue-100",
        "icon": "auto_awesome",
        "pulse": True,
    },
    "ready_for_analysis": {
        "label": "Ready",
        "color": "bg-amber-500",
        "text": "text-amber-100",
        "icon": "check_circle",
    },
    "analysis_queued": {
        "label": "Analysis Queued",
        "color": "bg-indigo-500",
        "text": "text-indigo-100",
        "icon": "pending",
    },
    "processing": {
        "label": "Processing",
        "color": "bg-purple-500",
        "text": "text-purple-100",
        "icon": "sync",
        "pulse": True,
    },
    "completed": {
        "label": "Completed",
        "color": "bg-emerald-500",
        "text": "text-emerald-100",
        "icon": "task_alt",
    },
    "failed": {
        "label": "Failed",
        "color": "bg-red-500",
        "text": "text-red-100",
        "icon": "error",
    },
}


def _format_file_size(size_bytes: Optional[int]) -> str:
    """Format file size in human-readable format."""
    if not size_bytes:
        return ""
    for unit in ["B", "KB", "MB", "GB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}" if unit != "B" else f"{size_bytes} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


def _format_word_count(count: Optional[int]) -> str:
    """Format word count with K suffix for large numbers."""
    if not count:
        return ""
    if count >= 1000:
        return f"{count / 1000:.1f}K words"
    return f"{count} words"


def render_documents_panel(state: BatchSessionState, ensure_batch: Callable[[], Awaitable[str]]):
    """Render the document summaries panel with modern card design."""
    client = context.client

    def notify(message: str, **kwargs) -> None:
        if client is None:
            return
        with client:
            ui.notify(message, **kwargs)

    # State
    selected_ids: set[str] = set()
    view_mode = {"value": "cards"}  # "cards" or "table"
    filter_status = {"value": "all"}
    card_container_ref: Dict[str, ui.element] = {}

    document_lock = asyncio.Lock()
    extraction_lock = asyncio.Lock()

    async def refresh_documents() -> None:
        """Refresh documents from backend."""
        if document_lock.locked():
            return
        async with document_lock:
            if not state.batch_id:
                state.documents = []
                rebuild_view()
                return
            response = await backend_client.list_documents(state.batch_id)
            state.update_documents(response.documents)
            rebuild_view()

    async def refresh_extraction_outputs() -> None:
        """Refresh extraction outputs and FIA metadata from backend."""
        if extraction_lock.locked():
            return
        async with extraction_lock:
            if not state.batch_id:
                state.extraction_outputs = {}
                return
            response = await backend_client.list_extraction_results(state.batch_id)
            state.update_extraction_outputs(response)

    def _latest_output(document_id: str) -> Optional[AgentOutputPayload]:
        outputs = state.extraction_outputs.get(document_id) or []
        if not outputs:
            return None
        return max(outputs, key=lambda output: output.updated_at)

    def _extract_fia_display_data(output: Optional[AgentOutputPayload]) -> Dict[str, Any]:
        if output is None:
            return {}
        payload = output.payload if isinstance(output.payload, dict) else {}
        results = payload.get("results") if isinstance(payload.get("results"), dict) else {}
        metrics = results.get("metrics") if isinstance(results.get("metrics"), dict) else {}
        validation = (
            output.fia_validation_result
            if isinstance(output.fia_validation_result, dict)
            else (results.get("validation") if isinstance(results.get("validation"), dict) else None)
        )

        schemas_used = output.fia_schemas_used
        if not isinstance(schemas_used, list):
            schemas_used = metrics.get("fia_schema_ids")
        if not isinstance(schemas_used, list):
            schemas_used = []

        confidence = output.fia_classification_confidence
        if not isinstance(confidence, (int, float)):
            metric_confidence = metrics.get("fia_classification_confidence")
            confidence = float(metric_confidence) if isinstance(metric_confidence, (int, float)) else None

        return {
            "document_type": output.fia_document_type or metrics.get("fia_document_type"),
            "classification_method": output.fia_classification_method or metrics.get("fia_classification_method"),
            "classification_confidence": confidence,
            "schemas_used": [str(item) for item in schemas_used if str(item).strip()],
            "validation": validation,
            "strategy": results.get("strategy"),
        }

    def rebuild_view() -> None:
        """Rebuild the document view based on current state and filters."""
        if "container" not in card_container_ref:
            return

        container = card_container_ref["container"]
        container.clear()

        # Filter documents
        docs = state.documents
        if filter_status["value"] != "all":
            docs = [d for d in docs if d.status == filter_status["value"]]

        if not docs:
            with container:
                with ui.column().classes("items-center justify-center py-12 text-center"):
                    ui.icon("description", size="3rem").classes("text-slate-600")
                    ui.label("No documents yet").classes("text-lg text-slate-500 mt-2")
                    ui.label(
                        "Upload documents or select from server files to get started"
                    ).classes("text-sm text-slate-600")
            return

        if view_mode["value"] == "cards":
            with container:
                for doc in docs:
                    render_document_card(doc)
        else:
            with container:
                render_documents_table(docs)

    def toggle_selection(doc_id: str) -> None:
        """Toggle document selection."""
        if doc_id in selected_ids:
            selected_ids.discard(doc_id)
        else:
            selected_ids.add(doc_id)
        update_selection_count()

    def update_selection_count() -> None:
        """Update the selection count display."""
        if "selection_label" in card_container_ref:
            card_container_ref["selection_label"].set_text(
                f"{len(selected_ids)} selected" if selected_ids else "None selected"
            )

    def render_document_card(doc: DocumentSummary) -> None:
        """Render a single document as a card."""
        status_cfg = STATUS_CONFIG.get(doc.status, STATUS_CONFIG["queued"])
        is_selected = doc.document_id in selected_ids

        card_classes = (
            "w-full rounded-lg border p-4 transition-all cursor-pointer hover:border-slate-600 "
            + ("border-emerald-500 bg-emerald-500/10" if is_selected else "border-slate-700 bg-slate-800/40")
        )

        with ui.card().classes(card_classes).on(
            "click", lambda _, d=doc: open_document_detail(d)
        ):
            # Header row: checkbox, filename, status badge
            with ui.row().classes("items-start justify-between w-full gap-3"):
                # Left side: checkbox + file info
                with ui.row().classes("items-start gap-3 flex-1 min-w-0"):
                    ui.checkbox(
                        value=is_selected,
                        on_change=lambda e, d=doc.document_id: toggle_selection(d),
                    ).classes("mt-1").props("dense")

                    with ui.column().classes("flex-1 min-w-0 gap-1"):
                        # Filename with icon
                        with ui.row().classes("items-center gap-2"):
                            ui.icon("description", size="sm").classes("text-slate-400")
                            ui.label(doc.filename).classes(
                                "font-medium text-slate-100 truncate"
                            )

                        # Meta info row
                        with ui.row().classes("items-center gap-3 text-xs text-slate-500"):
                            if doc.word_count:
                                with ui.row().classes("items-center gap-1"):
                                    ui.icon("notes", size="xs")
                                    ui.label(_format_word_count(doc.word_count))
                            if doc.size_bytes:
                                with ui.row().classes("items-center gap-1"):
                                    ui.icon("storage", size="xs")
                                    ui.label(_format_file_size(doc.size_bytes))
                            if doc.content_type:
                                ui.label(doc.content_type.split("/")[-1].upper()).classes(
                                    "px-1.5 py-0.5 rounded bg-slate-700/50"
                                )

                # Right side: status badge
                badge_classes = f"px-2 py-1 rounded-full text-xs font-medium flex items-center gap-1 {status_cfg['color']} {status_cfg['text']}"
                if status_cfg.get("pulse"):
                    badge_classes += " animate-pulse"

                with ui.row().classes(badge_classes):
                    ui.icon(status_cfg["icon"], size="xs")
                    ui.label(status_cfg["label"])

            # Summary section
            if doc.summary:
                ui.separator().classes("my-3 bg-slate-700/50")

                with ui.column().classes("gap-2"):
                    # Summary text
                    summary_preview = doc.summary[:200] + "..." if len(doc.summary) > 200 else doc.summary
                    ui.label(summary_preview).classes("text-sm text-slate-300 leading-relaxed")

                    # Highlights
                    if doc.summary_highlights:
                        with ui.row().classes("flex-wrap gap-2 mt-2"):
                            for highlight in doc.summary_highlights[:3]:
                                with ui.row().classes(
                                    "items-center gap-1 px-2 py-1 rounded bg-slate-700/40 text-xs text-slate-400"
                                ):
                                    ui.icon("arrow_right", size="xs").classes("text-emerald-400")
                                    ui.label(highlight[:60] + "..." if len(highlight) > 60 else highlight)

            elif doc.status == "summarizing":
                ui.separator().classes("my-3 bg-slate-700/50")
                with ui.row().classes("items-center gap-2 text-sm text-slate-500"):
                    ui.spinner(size="sm").classes("text-blue-400")
                    ui.label("Generating summary...")

    def render_documents_table(docs: List[DocumentSummary]) -> None:
        """Render documents in table format."""
        columns = [
            {"name": "select", "label": "", "field": "select", "align": "center"},
            {"name": "filename", "label": "Filename", "field": "filename", "align": "left"},
            {"name": "status", "label": "Status", "field": "status_label", "align": "center"},
            {"name": "words", "label": "Words", "field": "word_count", "align": "right"},
            {"name": "summary", "label": "Summary", "field": "summary_preview", "align": "left"},
        ]

        rows = []
        for doc in docs:
            status_cfg = STATUS_CONFIG.get(doc.status, STATUS_CONFIG["queued"])
            rows.append({
                "document_id": doc.document_id,
                "filename": doc.filename,
                "status": doc.status,
                "status_label": status_cfg["label"],
                "word_count": _format_word_count(doc.word_count) or "-",
                "summary_preview": (doc.summary or "")[:100] + "..." if doc.summary and len(doc.summary) > 100 else (doc.summary or "-"),
            })

        table = ui.table(columns=columns, rows=rows).classes("w-full text-slate-100")
        table.props('wrap-cells grid row-key=document_id dense')
        table.on("rowClick", lambda e: handle_table_row_click(e, docs))

    def handle_table_row_click(event, docs: List[DocumentSummary]) -> None:
        """Handle table row click to open detail dialog."""
        doc_id = None
        if isinstance(event.args, dict):
            if "row" in event.args and isinstance(event.args["row"], dict):
                doc_id = event.args["row"].get("document_id")
        if doc_id:
            doc = next((d for d in docs if d.document_id == doc_id), None)
            if doc:
                open_document_detail(doc)

    # Detail dialog
    detail_dialog = ui.dialog().classes("w-full max-w-2xl")

    def open_document_detail(doc: DocumentSummary) -> None:
        """Open the document detail dialog."""
        detail_dialog.clear()
        status_cfg = STATUS_CONFIG.get(doc.status, STATUS_CONFIG["queued"])

        with detail_dialog:
            with ui.card().classes("w-full bg-slate-900 border border-slate-700"):
                # Header
                with ui.row().classes("items-start justify-between w-full"):
                    with ui.column().classes("gap-1"):
                        ui.label(doc.filename).classes("text-xl font-semibold text-slate-100")
                        with ui.row().classes("items-center gap-3 text-sm text-slate-400"):
                            if doc.word_count:
                                ui.label(f"{doc.word_count:,} words")
                            if doc.character_count:
                                ui.label(f"{doc.character_count:,} chars")
                            if doc.size_bytes:
                                ui.label(_format_file_size(doc.size_bytes))

                    # Status badge
                    with ui.row().classes(
                        f"px-3 py-1.5 rounded-full text-sm font-medium {status_cfg['color']} {status_cfg['text']}"
                    ):
                        ui.icon(status_cfg["icon"], size="sm")
                        ui.label(status_cfg["label"])

                ui.separator().classes("my-4 bg-slate-700")

                # Summary section
                with ui.column().classes("gap-3"):
                    ui.label("Summary").classes("text-sm font-semibold text-slate-400 uppercase tracking-wide")

                    if doc.summary:
                        ui.label(doc.summary).classes("text-slate-200 leading-relaxed")
                    else:
                        ui.label("No summary available yet.").classes("text-slate-500 italic")

                    # Highlights
                    if doc.summary_highlights:
                        ui.label("Key Points").classes(
                            "text-sm font-semibold text-slate-400 uppercase tracking-wide mt-4"
                        )
                        with ui.column().classes("gap-2"):
                            for highlight in doc.summary_highlights:
                                with ui.row().classes("items-start gap-2"):
                                    ui.icon("chevron_right", size="sm").classes("text-emerald-400 mt-0.5")
                                    ui.label(highlight).classes("text-sm text-slate-300")

                # Workflow metrics (loaded async)
                metrics_container = ui.column().classes("mt-4 gap-2")

                async def load_workflow_data() -> None:
                    if not state.batch_id:
                        return
                    workflow = state.workflow_cache.get(doc.document_id)
                    if not workflow:
                        workflow = await backend_client.get_workflow_state(state.batch_id, doc.document_id)
                        if workflow:
                            state.cache_workflow_state(doc.document_id, workflow)
                    await refresh_extraction_outputs()
                    latest_output = _latest_output(doc.document_id)
                    fia_display = _extract_fia_display_data(latest_output)

                    metrics_container.clear()
                    with metrics_container:
                        if workflow and (workflow.summary or workflow.analysis):
                            ui.label("Processing Metrics").classes(
                                "text-sm font-semibold text-slate-400 uppercase tracking-wide"
                            )
                            with ui.row().classes("flex-wrap gap-3"):
                                if workflow.summary and workflow.summary.metrics:
                                    for key, val in workflow.summary.metrics.items():
                                        if isinstance(val, (int, float)):
                                            with ui.column().classes(
                                                "px-3 py-2 rounded bg-slate-800/60 border border-slate-700"
                                            ):
                                                ui.label(str(key).replace("_", " ").title()).classes(
                                                    "text-xs text-slate-500"
                                                )
                                                ui.label(
                                                    f"{val:.2f}" if isinstance(val, float) else str(val)
                                                ).classes("text-sm font-medium text-slate-200")

                        if fia_display.get("document_type"):
                            ui.label("Schema-Aware Extraction").classes(
                                "text-sm font-semibold text-slate-400 uppercase tracking-wide mt-2"
                            )

                            with ui.row().classes("items-center gap-2 flex-wrap"):
                                ui.icon("schema").classes("text-amber-400")
                                ui.label(str(fia_display["document_type"])).classes(
                                    "text-sm font-medium text-slate-100"
                                )
                                method = fia_display.get("classification_method")
                                if method:
                                    ui.label(f"Method: {method}").classes(
                                        "text-xs text-slate-400 px-2 py-0.5 rounded bg-slate-800/60"
                                    )
                                confidence = fia_display.get("classification_confidence")
                                if isinstance(confidence, (int, float)):
                                    ui.label(f"Confidence: {confidence:.0%}").classes(
                                        "text-xs text-slate-400 px-2 py-0.5 rounded bg-slate-800/60"
                                    )
                                strategy = fia_display.get("strategy")
                                if strategy:
                                    ui.label(f"Strategy: {strategy}").classes(
                                        "text-xs text-slate-400 px-2 py-0.5 rounded bg-slate-800/60"
                                    )

                            schemas_used = fia_display.get("schemas_used") or []
                            if schemas_used:
                                with ui.row().classes("items-center gap-2 flex-wrap mt-2"):
                                    ui.label("Schemas:").classes("text-xs text-slate-500")
                                    for schema in schemas_used[:8]:
                                        ui.label(schema).classes(
                                            "text-[11px] text-amber-200 px-2 py-0.5 rounded bg-amber-500/20"
                                        )

                            validation = fia_display.get("validation")
                            if isinstance(validation, dict):
                                is_valid = validation.get("is_valid")
                                coverage = validation.get("field_coverage")
                                errors = validation.get("errors") or []
                                warnings = validation.get("warnings") or []
                                with ui.row().classes("items-center gap-2 flex-wrap mt-2"):
                                    badge_color = "bg-emerald-500/20 text-emerald-200" if is_valid else "bg-red-500/20 text-red-200"
                                    badge_label = "Validation: Pass" if is_valid else "Validation: Needs Review"
                                    ui.label(badge_label).classes(f"text-[11px] px-2 py-0.5 rounded {badge_color}")
                                    if isinstance(coverage, (int, float)):
                                        ui.label(f"Coverage: {coverage:.0%}").classes(
                                            "text-[11px] text-slate-300 px-2 py-0.5 rounded bg-slate-800/60"
                                        )
                                    ui.label(f"Errors: {len(errors)}").classes(
                                        "text-[11px] text-slate-300 px-2 py-0.5 rounded bg-slate-800/60"
                                    )
                                    ui.label(f"Warnings: {len(warnings)}").classes(
                                        "text-[11px] text-slate-300 px-2 py-0.5 rounded bg-slate-800/60"
                                    )

                asyncio.create_task(load_workflow_data())

                ui.separator().classes("my-4 bg-slate-700")

                # Action buttons
                with ui.row().classes("gap-3"):
                    async def start_analysis() -> None:
                        await start_analysis_for_docs([doc.document_id])
                        detail_dialog.close()

                    async def reset_summary() -> None:
                        if state.batch_id:
                            await backend_client.remove_summary(state.batch_id, doc.document_id)
                            notify(f"Cleared summary for {doc.filename}", color="green")
                            await refresh_documents()
                        detail_dialog.close()

                    ui.button("Start Analysis", icon="play_arrow", on_click=start_analysis).classes(
                        "bg-emerald-500 text-slate-950 font-semibold"
                    )
                    ui.button("Reset Summary", icon="refresh", on_click=reset_summary).props("flat").classes(
                        "text-orange-400"
                    )
                    ui.button("Close", on_click=detail_dialog.close).props("flat").classes("text-slate-400")

        detail_dialog.open()

    async def start_analysis_for_docs(doc_ids: Optional[List[str]] = None) -> None:
        """Start analysis for specified documents or selected ones."""
        if not state.batch_id:
            await ensure_batch()

        target_ids = doc_ids or list(selected_ids) if selected_ids else None

        try:
            response = await backend_client.start_analysis(state.batch_id, target_ids)
        except Exception as exc:
            notify(f"Failed to start analysis: {exc}", color="red")
            return

        if response.queued:
            notify(f"Queued analysis for {len(response.queued)} document(s)", color="green")
        if response.skipped or response.missing:
            parts = []
            if response.skipped:
                parts.append(f"{len(response.skipped)} skipped")
            if response.missing:
                parts.append(f"{len(response.missing)} missing")
            notify("Some documents were not started: " + ", ".join(parts), color="orange")
        if not response.queued and not response.skipped and not response.missing:
            notify("No documents ready for analysis", color="orange")

        selected_ids.clear()
        update_selection_count()
        await refresh_documents()

    # Main panel layout
    with ui.card().classes("w-full min-w-0 bg-slate-900/60 border border-slate-800 text-slate-100"):
        # Header
        with ui.row().classes("items-center justify-between w-full"):
            with ui.row().classes("items-center gap-3"):
                ui.icon("folder_open", size="md").classes("text-emerald-400")
                ui.label("Document Summaries").classes("text-lg font-semibold")
                # Document count badge
                count_badge = ui.label("0").classes(
                    "px-2 py-0.5 rounded-full text-xs bg-slate-700 text-slate-300"
                )

            with ui.row().classes("items-center gap-2"):
                # View mode toggle
                def set_view(mode: str) -> None:
                    view_mode["value"] = mode
                    rebuild_view()

                with ui.button_group().props("flat"):
                    ui.button(icon="grid_view", on_click=lambda: set_view("cards")).props(
                        "flat" if view_mode["value"] != "cards" else ""
                    ).classes("text-slate-400" if view_mode["value"] != "cards" else "bg-slate-700")
                    ui.button(icon="view_list", on_click=lambda: set_view("table")).props(
                        "flat" if view_mode["value"] != "table" else ""
                    ).classes("text-slate-400" if view_mode["value"] != "table" else "bg-slate-700")

                ui.button(icon="refresh", on_click=lambda: asyncio.create_task(refresh_documents())).props(
                    "flat round dense"
                ).classes("text-slate-400")

        # Filters row
        with ui.row().classes("items-center gap-4 mt-3"):
            # Status filter
            status_options = ["all"] + list(STATUS_CONFIG.keys())
            status_labels = {"all": "All Statuses"} | {k: v["label"] for k, v in STATUS_CONFIG.items()}

            def on_filter_change(val: str) -> None:
                filter_status["value"] = val
                rebuild_view()

            ui.select(
                options=status_options,
                value=filter_status["value"],
                on_change=lambda e: on_filter_change(e.value),
            ).props('dense options-dense outlined').classes("min-w-40").bind_value_to(
                filter_status, "value", lambda x: status_labels.get(x, x)
            )

            # Selection info
            card_container_ref["selection_label"] = ui.label("None selected").classes(
                "text-xs text-slate-500"
            )

        # Document container - full width, scrollable with larger height
        card_container_ref["container"] = ui.column().classes("w-full gap-3 mt-4 max-h-[32rem] overflow-y-auto")

        # Action buttons
        with ui.row().classes("mt-4 gap-3 pt-3 border-t border-slate-700"):
            ui.button(
                "Start Analysis",
                icon="play_arrow",
                on_click=lambda: asyncio.create_task(start_analysis_for_docs()),
            ).classes("bg-emerald-500 text-slate-950 font-semibold")

            def select_all() -> None:
                selected_ids.clear()
                selected_ids.update(d.document_id for d in state.documents)
                update_selection_count()
                rebuild_view()

            def clear_selection() -> None:
                selected_ids.clear()
                update_selection_count()
                rebuild_view()

            ui.button("Select All", on_click=select_all).props("flat").classes("text-slate-400")
            ui.button("Clear Selection", on_click=clear_selection).props("flat").classes("text-slate-400")

    # Auto-refresh timer
    async def periodic_refresh() -> None:
        await refresh_documents()
        await refresh_extraction_outputs()
        if "container" in card_container_ref and state.documents:
            count_badge.set_text(str(len(state.documents)))

    ui.timer(INTERVALS.documents, lambda: asyncio.create_task(periodic_refresh()))

    # Initial load
    asyncio.create_task(refresh_documents())
    asyncio.create_task(refresh_extraction_outputs())
