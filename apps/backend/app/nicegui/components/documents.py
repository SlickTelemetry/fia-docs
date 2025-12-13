from __future__ import annotations

import asyncio
import json
from typing import Any, Awaitable, Callable, Dict, List, Optional

from nicegui import context, ui

from ...models.schemas import AgentOutputPayload
from ..backend import backend_client
from ..config import INTERVALS
from ..state import BatchSessionState, DocumentSummary

STATUS_LABELS = {
    "queued": "Queued",
    "summarizing": "Summarizing",
    "ready_for_analysis": "Ready",
    "analysis_queued": "Analysis queued",
    "processing": "Processing",
    "completed": "Analyzed",
    "failed": "Failed",
}


async def _refresh_documents(state: BatchSessionState, table: ui.table, selected_document_ids: set[str]) -> None:
    if not state.batch_id:
        table.rows = []
        selected_document_ids.clear()
        table._props["selected"] = []
        table.update()
        return
    response = await backend_client.list_documents(state.batch_id)
    state.update_documents(response.documents)
    table.rows = [_row_from_document(doc) for doc in response.documents]
    selected_document_ids.intersection_update({doc.document_id for doc in response.documents})
    table._props["selected"] = [
        row for row in table.rows if row["document_id"] in selected_document_ids
    ]
    table.update()


def render_documents_panel(state: BatchSessionState, ensure_batch: Callable[[], Awaitable[str]]):
    client = context.client

    def notify(message: str, **kwargs) -> None:
        if client is None:
            return
        with client:
            ui.notify(message, **kwargs)

    columns = [
        {"name": "filename", "label": "Filename", "field": "filename"},
        {"name": "status", "label": "Status", "field": "status_label"},
        {"name": "summary", "label": "Summary", "field": "summary"},
        {"name": "updated", "label": "Updated", "field": "updated_at"},
    ]
    with ui.card().classes("w-full min-w-0 bg-slate-900/60 border border-slate-800 text-slate-100"):
        ui.label("Document Summaries").classes("text-lg font-semibold")
        table = ui.table(columns=columns, rows=[]).classes(
            "w-full text-slate-100 mt-4"
        )
        table.props('wrap-cells grid row-key=document_id selection="multiple"')

    document_lock = asyncio.Lock()
    selected_document_ids: set[str] = set()

    def _extract_document_ids(payload: Any) -> set[str]:
        ids: set[str] = set()
        items: list[Any] = []
        if isinstance(payload, dict):
            for key in ("rows", "added", "selection", "selected", "keys", "addedKeys"):
                value = payload.get(key)
                if isinstance(value, list):
                    items.extend(value)
            if isinstance(payload.get("rowKey"), (str, int)):
                items.append(payload["rowKey"])
        elif isinstance(payload, list):
            items = payload
        for item in items:
            if isinstance(item, dict):
                doc_id = item.get("document_id") or item.get("id") or item.get("key")
            elif item is not None:
                doc_id = str(item)
            else:
                doc_id = None
            if doc_id:
                ids.add(doc_id)
        return ids

    def handle_selection(event) -> None:
        ids = _extract_document_ids(event.args)
        selected_document_ids.clear()
        selected_document_ids.update(ids)
        table._props["selected"] = [
            row for row in table.rows if row.get("document_id") in selected_document_ids
        ]
        table.update()

    table.on("selection", handle_selection)

    async def sync_documents() -> None:
        if document_lock.locked():
            return
        async with document_lock:
            await _refresh_documents(state, table, selected_document_ids)

    ui.timer(INTERVALS.documents, lambda: asyncio.create_task(sync_documents()))

    async def start_ready_documents(document_ids: Optional[List[str]] = None) -> None:
        if not state.batch_id:
            await ensure_batch()
        target_ids = document_ids
        used_selection = document_ids is None and bool(selected_document_ids)
        if target_ids is None and selected_document_ids:
            target_ids = list(selected_document_ids)
        try:
            response = await backend_client.start_analysis(state.batch_id, target_ids)
        except Exception as exc:  # noqa: BLE001
            notify(f"Failed to start analysis: {exc}", color="red")
            return
        queued_count = len(response.queued)
        skipped_count = len(response.skipped)
        missing_count = len(response.missing)
        if queued_count:
            notify(f"Queued analysis for {queued_count} document(s)", color="green")
        if skipped_count or missing_count:
            reasons = {getattr(item, "reason", None) for item in response.skipped}
            reason_text = "; ".join(sorted({r for r in reasons if r}))
            details: list[str] = []
            if skipped_count:
                details.append(f"{skipped_count} skipped" + (f" ({reason_text})" if reason_text else ""))
            if missing_count:
                details.append(f"{missing_count} missing")
            notify("Some documents were not started: " + ", ".join(details), color="orange")
        if not queued_count and not skipped_count and not missing_count:
            notify("No documents ready for analysis", color="orange")
        await sync_documents()
        if used_selection:
            selected_document_ids.clear()
            table._props["selected"] = []
            table.update()

    async def remove_summary(document: DocumentSummary) -> None:
        if not state.batch_id:
            await ensure_batch()
        await backend_client.remove_summary(state.batch_id, document.document_id)
        notify(f"Cleared summary for {document.filename}", color="green")
        await sync_documents()

    dialog = ui.dialog()

    def open_detail_dialog(document: DocumentSummary) -> None:
        dialog.clear()
        with dialog:
            ui.label(document.filename).classes("text-lg font-semibold text-slate-100")
            ui.label(f"Status: {STATUS_LABELS.get(document.status, document.status)}").classes(
                "text-sm text-slate-400"
            )
            if document.summary:
                ui.label(document.summary).classes("text-sm text-slate-200 mt-2")
            else:
                ui.label("No summary available yet.").classes("text-sm text-slate-500 mt-2")
            with ui.row().classes("mt-3 gap-3"):
                async def handle_start_analysis(document_id: str) -> None:
                    await start_ready_documents([document_id])

                async def handle_reset_summary(target: DocumentSummary) -> None:
                    await remove_summary(target)

                ui.button(
                    "Start analysis",
                    on_click=lambda doc_id=document.document_id: handle_start_analysis(doc_id),
                ).classes("bg-emerald-500 text-slate-950")
                ui.button(
                    "Reset summary",
                    on_click=lambda target=document: handle_reset_summary(target),
                ).classes("bg-rose-600 text-slate-100")
            workflow_container = ui.column().classes(
                "mt-4 w-full rounded-lg border border-slate-800 bg-slate-950/40 p-3"
            )

            async def hydrate_workflow() -> None:
                if not state.batch_id:
                    return
                workflow = state.workflow_cache.get(document.document_id)
                if workflow is None:
                    workflow = await backend_client.get_workflow_state(state.batch_id, document.document_id)
                    if workflow:
                        state.cache_workflow_state(document.document_id, workflow)
                workflow_container.clear()
                if not workflow:
                    with workflow_container:
                        ui.label("Workflow data unavailable yet.").classes("text-sm text-slate-500")
                    return
                with workflow_container:
                    ui.label("Summary Metrics").classes("text-sm font-semibold text-slate-200")
                    metrics = workflow.summary.metrics if workflow.summary else None
                    ui.label(_format_metrics(metrics)).classes("text-xs text-slate-400")
                    ui.label("Analysis Metrics").classes("text-sm font-semibold text-slate-200 mt-3")
                    analysis_metrics = workflow.analysis.metrics if workflow.analysis else None
                    ui.label(_format_metrics(analysis_metrics)).classes("text-xs text-slate-400")

            asyncio.create_task(hydrate_workflow())

            extraction_container = ui.column().classes(
                "mt-4 w-full rounded-lg border border-slate-800 bg-slate-950/40 p-3"
            )

            async def hydrate_extractions() -> None:
                if not state.batch_id:
                    return
                if not state.extraction_outputs:
                    response = await backend_client.list_extraction_results(state.batch_id)
                    state.update_extraction_outputs(response)
                outputs = state.extraction_outputs.get(document.document_id, [])
                extraction_container.clear()
                if not outputs:
                    with extraction_container:
                        ui.label("No extraction outputs yet.").classes("text-sm text-slate-500")
                    return
                for output in outputs:
                    with extraction_container:
                        ui.label(_format_output_title(output)).classes(
                            "text-sm font-semibold text-slate-200"
                        )
                        ui.label(f"Confidence: {round((output.confidence or 0) * 100)}%").classes(
                            "text-xs text-slate-400"
                        )
                        ui.button(
                            "Download JSON",
                            on_click=lambda payload=output.payload: ui.download(
                                json.dumps(payload, indent=2), filename=f"{output.schema_id}-extraction.json"
                            ),
                        ).classes("text-xs text-slate-950 bg-slate-200 mt-1")

            asyncio.create_task(hydrate_extractions())

        dialog.open()

    table.on("rowClick", lambda e: _handle_row_click(e, state, dialog, open_detail_dialog))

    async def handle_start_ready_documents() -> None:
        await start_ready_documents(None)

    async def handle_refresh() -> None:
        await sync_documents()

    with ui.row().classes("mt-4 gap-3"):
        ui.button(
            "Start analysis for ready documents",
            on_click=handle_start_ready_documents,
        ).classes("bg-emerald-500 text-slate-950")
        ui.button("Refresh", on_click=handle_refresh).props("flat")


def _row_from_document(document: DocumentSummary) -> Dict[str, str]:
    return {
        "document_id": document.document_id,
        "filename": document.filename,
        "status": document.status,
        "status_label": STATUS_LABELS.get(document.status, document.status),
        "summary": (document.summary or "").strip()[:140],
        "updated_at": document.updated_at,
    }


def _handle_row_click(event, state: BatchSessionState, dialog: ui.dialog, open_dialog: Callable[[DocumentSummary], None]) -> None:
    document_id: Optional[str] = None
    if isinstance(event.args, dict):
        if "row" in event.args and isinstance(event.args["row"], dict):
            document_id = event.args["row"].get("document_id")
        elif "rowKey" in event.args:
            document_id = event.args["rowKey"]
    if not document_id:
        return
    document = next((doc for doc in state.documents if doc.document_id == document_id), None)
    if document is None:
        return
    open_dialog(document)


def _format_metrics(metrics: Optional[dict]) -> str:
    if not metrics:
        return "No metrics provided"
    parts = []
    for key, value in metrics.items():
        if isinstance(value, (int, float)):
            parts.append(f"{key}={value}")
        elif isinstance(value, str):
            parts.append(f"{key}={value[:16]}")
    return " · ".join(parts) if parts else "No metrics provided"


def _format_output_title(output: AgentOutputPayload) -> str:
    payload = output.payload or {}
    schema = payload.get("schema") if isinstance(payload, dict) else None
    if isinstance(schema, dict):
        title = schema.get("title")
        if isinstance(title, str) and title.strip():
            return title
    return output.schema_id
