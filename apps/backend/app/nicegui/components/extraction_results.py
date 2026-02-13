from __future__ import annotations

import asyncio
import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from nicegui import ui

from ...models.schemas import AgentOutputPayload
from ..backend import backend_client
from ..config import INTERVALS
from ..state import BatchSessionState


def _format_timestamp(value: datetime | str | None) -> str:
    if value is None:
        return "—"
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return str(value)


def _to_metrics(output: AgentOutputPayload) -> Dict[str, Any]:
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
        "strategy": results.get("strategy"),
        "schemas_used": [str(item) for item in schemas_used if str(item).strip()],
        "validation": validation,
    }


def _serialize_payload(payload: Dict[str, Any], *, max_chars: int = 2500) -> str:
    try:
        rendered = json.dumps(payload, indent=2, ensure_ascii=False)
    except (TypeError, ValueError):
        return "{}"
    if len(rendered) <= max_chars:
        return rendered
    return f"{rendered[:max_chars]}\n... (truncated)"


def render_extraction_results_panel(state: BatchSessionState) -> None:
    filter_validation = {"value": "all"}
    refs: Dict[str, Any] = {}
    refresh_lock = asyncio.Lock()

    validation_options = {
        "all": "All",
        "pass": "Valid",
        "needs_review": "Needs Review",
        "unvalidated": "Unvalidated",
    }

    def _all_outputs() -> List[AgentOutputPayload]:
        rows: List[AgentOutputPayload] = []
        for outputs in state.extraction_outputs.values():
            rows.extend(outputs)
        return sorted(rows, key=lambda item: item.updated_at, reverse=True)

    def _validation_bucket(validation: Optional[Dict[str, Any]]) -> str:
        if not isinstance(validation, dict):
            return "unvalidated"
        return "pass" if validation.get("is_valid") else "needs_review"

    def _refresh_counts(outputs: List[AgentOutputPayload]) -> None:
        outputs_label = refs.get("outputs_label")
        docs_label = refs.get("docs_label")
        quality_label = refs.get("quality_label")
        if outputs_label is not None:
            outputs_label.text = str(len(outputs))
        if docs_label is not None:
            docs_label.text = str(len({output.document_id for output in outputs}))
        if quality_label is None:
            return
        validated = 0
        passed = 0
        for output in outputs:
            validation = _to_metrics(output).get("validation")
            if isinstance(validation, dict):
                validated += 1
                if validation.get("is_valid"):
                    passed += 1
        quality_label.text = f"{round((passed / validated) * 100)}%" if validated else "—"

    def rebuild() -> None:
        container = refs.get("container")
        if container is None:
            return
        container.clear()

        if not state.batch_id:
            with container:
                ui.label("Create a batch to view extraction results.").classes(
                    "text-sm text-slate-500"
                )
            _refresh_counts([])
            return

        outputs = _all_outputs()
        _refresh_counts(outputs)
        if not outputs:
            with container:
                ui.label("No extraction outputs yet.").classes("text-sm text-slate-500")
            return

        visible_outputs = []
        for output in outputs:
            metrics = _to_metrics(output)
            if filter_validation["value"] != "all":
                if _validation_bucket(metrics.get("validation")) != filter_validation["value"]:
                    continue
            visible_outputs.append((output, metrics))

        if not visible_outputs:
            with container:
                ui.label("No outputs match this filter.").classes("text-sm text-slate-500")
            return

        with container:
            for output, metrics in visible_outputs[:30]:
                validation = metrics.get("validation")
                validation_bucket = _validation_bucket(validation)
                border_color = {
                    "pass": "border-emerald-500/40",
                    "needs_review": "border-amber-500/40",
                    "unvalidated": "border-slate-700",
                }[validation_bucket]

                with ui.card().classes(
                    f"w-full bg-slate-950/40 border {border_color} text-slate-100 p-3"
                ):
                    with ui.row().classes("items-center justify-between w-full gap-2"):
                        filename = output.document_filename or output.document_id
                        ui.label(filename).classes("text-sm font-semibold truncate")
                        ui.label(_format_timestamp(output.updated_at)).classes(
                            "text-[11px] text-slate-500 shrink-0"
                        )

                    with ui.row().classes("items-center gap-2 flex-wrap mt-2"):
                        ui.label(output.schema_id).classes(
                            "text-[11px] text-slate-300 px-2 py-0.5 rounded bg-slate-800/70"
                        )
                        strategy = metrics.get("strategy")
                        if strategy:
                            ui.label(str(strategy)).classes(
                                "text-[11px] text-sky-200 px-2 py-0.5 rounded bg-sky-500/20"
                            )
                        document_type = metrics.get("document_type")
                        if document_type:
                            ui.label(str(document_type)).classes(
                                "text-[11px] text-amber-200 px-2 py-0.5 rounded bg-amber-500/20"
                            )
                        method = metrics.get("classification_method")
                        if method:
                            ui.label(f"method: {method}").classes(
                                "text-[11px] text-slate-300 px-2 py-0.5 rounded bg-slate-800/70"
                            )
                        confidence = metrics.get("classification_confidence")
                        if isinstance(confidence, (int, float)):
                            ui.label(f"{confidence:.0%}").classes(
                                "text-[11px] text-slate-300 px-2 py-0.5 rounded bg-slate-800/70"
                            )

                    schemas_used = metrics.get("schemas_used") or []
                    if schemas_used:
                        with ui.row().classes("items-center gap-2 flex-wrap mt-2"):
                            ui.label("schemas").classes("text-[11px] text-slate-500")
                            for schema_id in schemas_used[:8]:
                                ui.label(schema_id).classes(
                                    "text-[11px] text-emerald-200 px-2 py-0.5 rounded bg-emerald-500/20"
                                )

                    if isinstance(validation, dict):
                        coverage = validation.get("field_coverage")
                        errors = validation.get("errors") or []
                        warnings = validation.get("warnings") or []
                        with ui.row().classes("items-center gap-2 flex-wrap mt-2"):
                            state_style = (
                                "text-[11px] px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-200"
                                if validation.get("is_valid")
                                else "text-[11px] px-2 py-0.5 rounded bg-amber-500/20 text-amber-100"
                            )
                            ui.label("valid" if validation.get("is_valid") else "needs review").classes(
                                state_style
                            )
                            if isinstance(coverage, (int, float)):
                                ui.label(f"coverage {coverage:.0%}").classes(
                                    "text-[11px] text-slate-300 px-2 py-0.5 rounded bg-slate-800/70"
                                )
                            ui.label(f"errors {len(errors)}").classes(
                                "text-[11px] text-slate-300 px-2 py-0.5 rounded bg-slate-800/70"
                            )
                            ui.label(f"warnings {len(warnings)}").classes(
                                "text-[11px] text-slate-300 px-2 py-0.5 rounded bg-slate-800/70"
                            )

                    with ui.expansion("Payload JSON", icon="data_object").classes(
                        "w-full mt-2 bg-slate-900/30 border border-slate-800 rounded"
                    ):
                        ui.code(
                            _serialize_payload(output.payload),
                            language="json",
                        ).classes("w-full text-xs bg-slate-950/60")

    async def refresh_outputs() -> None:
        if refresh_lock.locked():
            return
        async with refresh_lock:
            if not state.batch_id:
                state.extraction_outputs = {}
                rebuild()
                return
            response = await backend_client.list_extraction_results(state.batch_id)
            state.update_extraction_outputs(response)
            rebuild()

    with ui.card().classes("w-full bg-slate-900/60 border border-slate-800 text-slate-100"):
        with ui.row().classes("items-center justify-between w-full"):
            ui.label("Extraction Results").classes("text-lg font-semibold")
            ui.button(
                icon="refresh",
                on_click=lambda: asyncio.create_task(refresh_outputs()),
            ).props("flat round dense")

        with ui.row().classes("items-center gap-3 text-xs text-slate-400 mt-2"):
            with ui.row().classes("items-center gap-1"):
                ui.label("outputs")
                refs["outputs_label"] = ui.label("0").classes("text-slate-200")
            with ui.row().classes("items-center gap-1"):
                ui.label("documents")
                refs["docs_label"] = ui.label("0").classes("text-slate-200")
            with ui.row().classes("items-center gap-1"):
                ui.label("valid ratio")
                refs["quality_label"] = ui.label("—").classes("text-slate-200")

        ui.select(
            options=validation_options,
            value=filter_validation["value"],
            label="Validation",
        ).classes("w-full mt-3").on_value_change(
            lambda e: (
                filter_validation.__setitem__("value", str(e.value)),
                rebuild(),
            )
        )

        refs["container"] = ui.column().classes("w-full mt-3 max-h-[28rem] overflow-y-auto gap-3")

    ui.timer(INTERVALS.extraction, lambda: asyncio.create_task(refresh_outputs()))
    asyncio.create_task(refresh_outputs())
