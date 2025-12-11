from __future__ import annotations

import asyncio
import json
from typing import Any, Awaitable, Callable, Iterable, List

from nicegui import ui

from ..backend import backend_client
from ..config import INTERVALS
from ..state import BatchSessionState, SchemaVariant


def _view_button_classes(is_active: bool) -> str:
    base = "px-3 py-1 text-xs font-semibold transition focus:outline-none"
    if is_active:
        return f"{base} bg-emerald-500 text-slate-950"
    return f"{base} bg-slate-900/40 text-slate-400 hover:text-slate-200"


def render_schema_panel(state: BatchSessionState, ensure_batch: Callable[[], Awaitable[str]]):
    scope_options = ["documents", "unified"]
    view_modes = [
        ("cards", "Default"),
        ("json", "JSON"),
        ("table", "Table"),
    ]
    scope_state = {"value": "documents"}
    view_state = {"value": "cards"}
    selection_label_holder: dict[str, ui.label] = {} 
    view_button_refs: dict[str, ui.button] = {}
    async def refresh_schemas() -> None:
        if not state.batch_id:
            return
        response = await backend_client.get_schema_proposals(state.batch_id)
        state.update_schema_variants(response)
        rebuild_view()

    def rebuild_view() -> None:
        container.clear()
        variants = _filter_variants(state.schema_variants, scope_state["value"])
        if not variants:
            with container:
                ui.label("No schema proposals yet.").classes("text-sm text-slate-500")
            return
        if view_state["value"] == "cards":
            with container:
                for variant in variants:
                    _render_card_variant(state, variant, toggle_selection)
        elif view_state["value"] == "json":
            with container:
                serialized = json.dumps(
                    [variant.model_dump() for variant in variants],
                    indent=2,
                    ensure_ascii=False,
                )
                ui.code(
                    serialized,
                    language="json",
                ).classes("w-full bg-slate-950/60 text-xs")
        else:
            with container:
                for variant in variants:
                    _render_table_variant(state, variant, toggle_selection)

    async def submit_selection() -> None:
        if not state.batch_id:
            await ensure_batch()
        if not state.selected_schema_ids:
            ui.notify("Select at least one schema", color="orange")
            return
        await backend_client.select_schemas(state.batch_id, state.selected_schema_ids)
        ui.notify("Submitted schema selections", color="green")

    with ui.card().classes("w-full bg-slate-900/60 border border-slate-800 text-slate-100"):
        with ui.row().classes("items-center justify-between w-full"):
            ui.label("Schema Proposals").classes("text-lg font-semibold")
            ui.button(icon="refresh", on_click=refresh_schemas).props("flat round dense")
        with ui.row().classes("items-center gap-3 mt-3"):
            ui.select(scope_options, value=scope_state["value"], label="Scope").on_value_change(
                lambda e: (scope_state.__setitem__("value", e.value), rebuild_view())
            )
            with ui.row().classes("inline-flex overflow-hidden rounded border border-slate-700"):
                for value, label in view_modes:
                    button = (
                        ui.button(
                            label,
                            on_click=lambda _, target=value: _set_view_mode(target),
                        )
                        .props("flat")
                        .classes(_view_button_classes(value == view_state["value"]))
                    )
                    view_button_refs[value] = button
            selection_label_holder["label"] = ui.label(
                f"Selected: {len(state.selected_schema_ids)}"
            ).classes("text-xs text-slate-400")
        ui.button(
            "Submit Selection",
            on_click=submit_selection,
        ).classes("mt-3 bg-emerald-500 text-slate-950 font-semibold")
        container = ui.column().classes("mt-4 space-y-3")

    def _update_selection_label() -> None:
        label = selection_label_holder.get("label")
        if label is not None:
            label.text = f"Selected: {len(state.selected_schema_ids)}"

    def _update_view_buttons() -> None:
        for value, button in view_button_refs.items():
            button.classes(_view_button_classes(value == view_state["value"]))

    def _set_view_mode(value: str) -> None:
        if view_state["value"] == value:
            return
        view_state["value"] = value
        _update_view_buttons()
        rebuild_view()

    ui.timer(INTERVALS.schemas, lambda: asyncio.create_task(refresh_schemas()))
    asyncio.create_task(refresh_schemas())
    _update_selection_label()
    _update_view_buttons()

    def toggle_selection(schema_id: str, value: bool) -> None:
        if value:
            state.selected_schema_ids.add(schema_id)
        else:
            state.selected_schema_ids.discard(schema_id)
        _update_selection_label()
        rebuild_view()


def _filter_variants(variants: Iterable[SchemaVariant], scope: str) -> List[SchemaVariant]:
    filtered: List[SchemaVariant] = []
    for variant in variants:
        if scope == "documents" and variant.document_id:
            filtered.append(variant)
        elif scope == "unified" and not variant.document_id:
            filtered.append(variant)
    return filtered


def _get_field_value(field: Any, key: str, default: Any = None) -> Any:
    if isinstance(field, dict):
        return field.get(key, default)
    return getattr(field, key, default)


def _stringify_value(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, (str, int, float, bool)):
        return str(value)
    try:
        return json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(value)


def _format_sample_value(value: Any) -> str:
    if value is None:
        return "—"
    return _stringify_value(value)


def _format_enum_values(value: Any) -> str:
    if not isinstance(value, list) or not value:
        return "—"
    return ", ".join(_stringify_value(item) for item in value)


def _format_yes_no(value: Any) -> str:
    return "Yes" if bool(value) else "No"


def _render_card_variant(
    state: BatchSessionState,
    variant: SchemaVariant,
    toggle_selection: Callable[[str, bool], None],
) -> None:
    is_selected = variant.schema_id in state.selected_schema_ids
    with ui.card().classes(
        f"border {'border-emerald-500' if is_selected else 'border-slate-800'} bg-slate-950/40"
    ):
        with ui.row().classes("items-center justify-between w-full"):
            ui.label(variant.title or variant.schema_id).classes("text-base font-semibold")
            ui.switch("Select", value=is_selected).on_value_change(
                lambda e, schema_id=variant.schema_id: toggle_selection(schema_id, bool(e.value))
            )
        if variant.document_label:
            ui.label(f"Document: {variant.document_label}").classes("text-xs text-slate-400")
        ui.label(f"Confidence: {round(variant.confidence * 100)}%").classes("text-xs text-slate-400 mt-2")
        for field in variant.fields[:6]:
            field_title = _get_field_value(field, "title")
            field_name = _get_field_value(field, "name", "Field")
            field_format = _get_field_value(field, "format")
            with ui.column().classes("text-xs text-slate-300 mt-1"):
                ui.label(field_title or field_name or "Field").classes("font-semibold")
                details = []
                if _get_field_value(field, "required"):
                    details.append("Required")
                if _get_field_value(field, "nullable"):
                    details.append("Nullable")
                if field_format:
                    details.append(f"Format: {field_format}")
                if details:
                    ui.label(" · ".join(details)).classes("text-[11px] text-slate-500")
                sample = _get_field_value(field, "sample_value")
                if sample is not None:
                    preview = _stringify_value(sample)
                    ui.label(preview[:80]).classes("text-[11px] text-slate-400")


def _render_table_variant(
    state: BatchSessionState,
    variant: SchemaVariant,
    toggle_selection: Callable[[str, bool], None],
) -> None:
    is_selected = variant.schema_id in state.selected_schema_ids
    header_classes = (
        "px-3 py-1 text-xs font-semibold rounded bg-emerald-500 text-slate-950"
        if is_selected
        else "px-3 py-1 text-xs font-semibold rounded border border-slate-600 text-slate-200"
    )
    with ui.card().classes(
        f"border {'border-emerald-500' if is_selected else 'border-slate-800'} bg-slate-950/40"
    ):
        with ui.row().classes("items-center justify-between w-full"):
            with ui.column().classes("gap-1"):
                ui.label(variant.title or variant.schema_id).classes("text-base font-semibold")
                meta_details = [
                    f"{round(variant.confidence * 100)}% confidence",
                    f"{len(variant.fields)} field{'s' if len(variant.fields) != 1 else ''}",
                ]
                ui.label(" · ".join(meta_details)).classes("text-xs text-slate-400")
                if variant.document_label:
                    ui.label(f"Document: {variant.document_label}").classes("text-[11px] text-slate-500")
            ui.button(
                "Selected" if is_selected else "Select",
                on_click=lambda schema_id=variant.schema_id, target=not is_selected: toggle_selection(
                    schema_id, target
                ),
            ).classes(header_classes).props("dense")
        columns = [
            {"name": "name", "label": "Field Name", "field": "name"},
            {"name": "title", "label": "Title", "field": "title"},
            {"name": "type", "label": "Type", "field": "type"},
            {"name": "category", "label": "Category", "field": "category"},
            {"name": "description", "label": "Description", "field": "description"},
            {"name": "required", "label": "Required", "field": "required"},
            {"name": "nullable", "label": "Nullable", "field": "nullable"},
            {"name": "format", "label": "Format", "field": "format"},
            {"name": "unit", "label": "Unit", "field": "unit"},
            {"name": "source", "label": "Source", "field": "source"},
            {"name": "enum_values", "label": "Enum Values", "field": "enum_values"},
            {"name": "regex", "label": "Regex", "field": "regex"},
            {"name": "sample", "label": "Sample Value", "field": "sample"},
        ]
        rows: List[dict[str, str]] = []
        for index, field in enumerate(variant.fields):
            field_name = _get_field_value(field, "name") or f"field_{index + 1}"
            field_type = _get_field_value(field, "type")
            rows.append(
                {
                    "id": f"{variant.schema_id}-{field_name}-{index}",
                    "name": field_name,
                    "title": _get_field_value(field, "title") or field_name,
                    "type": field_type.upper() if isinstance(field_type, str) else "—",
                    "category": _get_field_value(field, "category") or "—",
                    "description": _get_field_value(field, "description") or "—",
                    "required": _format_yes_no(_get_field_value(field, "required")),
                    "nullable": _format_yes_no(_get_field_value(field, "nullable")),
                    "format": _get_field_value(field, "format") or "—",
                    "unit": _get_field_value(field, "unit") or "—",
                    "source": _get_field_value(field, "source_section") or "—",
                    "enum_values": _format_enum_values(_get_field_value(field, "enum_values")),
                    "regex": _get_field_value(field, "regex") or "—",
                    "sample": _format_sample_value(_get_field_value(field, "sample_value")),
                }
            )
        table = ui.table(columns=columns, rows=rows).classes("w-full text-xs text-slate-200 mt-3")
        table.props(
            "wrap-cells dense flat square grid row-key=id hide-bottom "
            "no-data-label='No fields proposed yet.'"
        )
