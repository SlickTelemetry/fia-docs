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
                _render_schemas_table(state, variants, toggle_selection)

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


def _render_schemas_table(
    state: BatchSessionState,
    variants: List[SchemaVariant],
    toggle_selection: Callable[[str, bool], None],
) -> None:
    """Render schema proposals with their fields in tables."""
    ui.add_head_html("""
    <style>
        .schema-fields-table {
            width: 100% !important;
        }
        .schema-fields-table .q-table__container {
            width: 100% !important;
        }
        .schema-fields-table table {
            width: 100% !important;
            table-layout: fixed;
        }
        .schema-fields-table thead tr th {
            background: rgb(30 41 59);
            color: rgb(226 232 240);
            font-weight: 600;
            font-size: 0.7rem;
            padding: 6px 8px;
        }
        .schema-fields-table tbody tr td {
            font-size: 0.75rem;
            color: rgb(203 213 225);
            padding: 4px 8px;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .schema-fields-table tbody tr:hover td {
            background: rgb(51 65 85 / 0.3);
        }
        .schema-data-table thead tr th {
            background: rgb(30 41 59);
            color: rgb(226 232 240);
            font-weight: 600;
            font-size: 0.65rem;
            padding: 4px 6px;
        }
        .schema-data-table tbody tr td {
            font-size: 0.7rem;
            color: rgb(203 213 225);
            padding: 3px 6px;
        }
        .schema-data-table tbody tr:hover td {
            background: rgb(51 65 85 / 0.3);
        }
    </style>
    """)

    for variant in variants:
        is_selected = variant.schema_id in state.selected_schema_ids
        border_class = "border-emerald-500" if is_selected else "border-slate-700"

        with ui.element("div").classes(f"mb-4 rounded border {border_class} bg-slate-950/40 w-full"):
            # Schema header
            with ui.element("div").classes(
                "flex items-center justify-between px-3 py-2 border-b border-slate-700 bg-slate-900/60"
            ):
                with ui.row().classes("items-center gap-3"):
                    ui.checkbox(
                        value=is_selected,
                        on_change=lambda e, sid=variant.schema_id: toggle_selection(sid, e.value),
                    ).props("dense")
                    with ui.column().classes("gap-0"):
                        ui.label(variant.title or variant.schema_id).classes(
                            "text-sm font-semibold text-slate-100"
                        )
                        meta = f"{round(variant.confidence * 100)}% confidence · {len(variant.fields)} fields"
                        if variant.document_label:
                            meta += f" · {variant.document_label}"
                        ui.label(meta).classes("text-[11px] text-slate-400")

            # Render each field
            for idx, field in enumerate(variant.fields):
                field_type = _get_field_value(field, "type") or "string"

                if field_type == "array":
                    # Render array-of-objects (table data)
                    _render_array_field(variant.schema_id, idx, field)
                else:
                    # Render simple field
                    _render_simple_field(variant.schema_id, idx, field)


def _render_simple_field(schema_id: str, idx: int, field: Any) -> None:
    """Render a simple (non-array) field."""
    field_name = _get_field_value(field, "name") or f"field_{idx + 1}"
    field_type = _get_field_value(field, "type") or "string"
    field_title = _get_field_value(field, "title") or field_name
    description = _get_field_value(field, "description") or "—"
    required = _get_field_value(field, "required")
    sample = _get_field_value(field, "sample_value")

    with ui.element("div").classes("px-3 py-2 border-b border-slate-800"):
        with ui.row().classes("items-center gap-4"):
            ui.label(field_title).classes("text-sm font-medium text-slate-200 w-32")
            ui.label(field_type.upper()).classes("text-xs text-sky-400 w-16")
            ui.label(description[:50]).classes("text-xs text-slate-400 flex-1")
            if required:
                ui.label("Required").classes("text-[10px] text-amber-400")
            if sample is not None:
                ui.label(f"Sample: {_format_sample_value(sample)[:30]}").classes(
                    "text-[10px] text-slate-500"
                )


def _render_array_field(schema_id: str, idx: int, field: Any) -> None:
    """Render an array-of-objects field with its data table."""
    field_name = _get_field_value(field, "name") or f"table_{idx + 1}"
    field_title = _get_field_value(field, "title") or field_name
    row_count = _get_field_value(field, "row_count") or 0
    items = _get_field_value(field, "items") or {}

    # Handle both dict and SchemaField for items
    if hasattr(items, "properties"):
        properties = items.properties or []
    else:
        properties = _get_field_value(items, "properties") or []

    # Get full data or sample data
    full_data = _get_field_value(field, "full_data") or []
    sample_data = _get_field_value(field, "sample_value") or []
    data_rows = full_data if full_data else sample_data

    with ui.element("div").classes("px-3 py-2"):
        # Table header
        with ui.row().classes("items-center gap-2 mb-2"):
            ui.icon("table_chart").classes("text-emerald-400")
            ui.label(field_title).classes("text-sm font-semibold text-slate-100")
            ui.label(f"({row_count} rows, {len(properties)} columns)").classes(
                "text-xs text-slate-400"
            )

        if not properties:
            ui.label("No column definitions").classes("text-xs text-slate-500")
            return

        # Build dynamic columns from properties
        columns: List[dict] = []
        for prop in properties:
            prop_name = _get_field_value(prop, "name") or "col"
            prop_title = _get_field_value(prop, "title") or prop_name
            columns.append({
                "name": prop_name,
                "label": prop_title,
                "field": prop_name,
                "align": "left",
            })

        # Build rows from data
        table_rows: List[dict] = []
        for row_idx, row_data in enumerate(data_rows):
            if not isinstance(row_data, dict):
                continue
            row = {"id": f"{schema_id}-{idx}-{row_idx}"}
            for prop in properties:
                prop_name = _get_field_value(prop, "name") or "col"
                value = row_data.get(prop_name, "—")
                row[prop_name] = _stringify_value(value) if value is not None else "—"
            table_rows.append(row)

        if not table_rows:
            ui.label("No data rows").classes("text-xs text-slate-500")
            return

        # Render data table
        with ui.element("div").classes("w-full overflow-x-auto"):
            table = ui.table(
                columns=columns,
                rows=table_rows,
                row_key="id",
            ).classes("w-full schema-data-table").style("width: 100%; min-width: 100%;")
            table.props(
                "flat dense bordered separator=cell hide-bottom "
                "no-data-label='No data' virtual-scroll"
            )

            # Show row count info
            if len(table_rows) < row_count:
                ui.label(f"Showing {len(table_rows)} of {row_count} rows").classes(
                    "text-[10px] text-slate-500 mt-1"
                )
