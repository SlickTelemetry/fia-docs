from __future__ import annotations

from typing import Any, Dict, List

from nicegui import ui

from ...services.fia_schemas import get_registry


def render_fia_schema_browser() -> None:
    """Render a browser for predefined FIA document schema compositions."""
    registry = get_registry()
    type_infos = registry.get_all_document_types()
    if not type_infos:
        with ui.card().classes(
            "w-full bg-slate-900/60 border border-slate-800 text-slate-100"
        ):
            ui.label("FIA Schema Browser").classes("text-lg font-semibold")
            ui.label("No FIA schema definitions available.").classes(
                "text-sm text-slate-500"
            )
        return

    sorted_infos = sorted(type_infos, key=lambda item: str(item.get("display_name") or ""))
    info_by_type: Dict[str, Dict[str, Any]] = {
        str(item.get("document_type")): item
        for item in sorted_infos
        if item.get("document_type")
    }
    if not info_by_type:
        return

    options = {
        key: str(item.get("display_name") or key).strip() or key
        for key, item in info_by_type.items()
    }
    selected_type = {"value": next(iter(options.keys()))}
    refs: Dict[str, Any] = {}

    def _render_tokens(label: str, values: List[str], css: str) -> None:
        if not values:
            return
        with ui.column().classes("w-full gap-1 mt-2"):
            ui.label(label).classes("text-xs text-slate-500")
            with ui.row().classes("items-center gap-2 flex-wrap"):
                for value in values:
                    ui.label(value).classes(css)

    def rebuild() -> None:
        details = refs.get("details")
        if details is None:
            return
        details.clear()

        doc_info = info_by_type.get(selected_type["value"])
        if not doc_info:
            with details:
                ui.label("No schema metadata for selected type.").classes("text-sm text-slate-500")
            return

        schema_ids = [str(item) for item in (doc_info.get("schemas") or []) if str(item).strip()]
        schemas = [registry.get_schema(schema_id) for schema_id in schema_ids]
        schemas = [schema for schema in schemas if schema is not None]

        with details:
            description = str(doc_info.get("description") or "").strip()
            if description:
                ui.label(description).classes("text-sm text-slate-300")

            _render_tokens(
                "Schema Composition",
                schema_ids,
                "text-[11px] text-amber-200 px-2 py-0.5 rounded bg-amber-500/20",
            )
            _render_tokens(
                "Filename Patterns",
                [
                    str(item).strip()
                    for item in (doc_info.get("filename_patterns") or [])
                    if str(item).strip()
                ][:6],
                "text-[11px] text-slate-300 px-2 py-0.5 rounded bg-slate-800/60",
            )
            _render_tokens(
                "Content Indicators",
                [
                    str(item).strip()
                    for item in (doc_info.get("content_indicators") or [])
                    if str(item).strip()
                ][:8],
                "text-[11px] text-emerald-200 px-2 py-0.5 rounded bg-emerald-500/20",
            )

            for schema in schemas:
                heading = f"{schema.display_name} ({len(schema.fields)} fields)"
                with ui.expansion(heading, icon="schema").classes(
                    "w-full mt-3 bg-slate-950/40 border border-slate-800 rounded"
                ):
                    with ui.row().classes("items-center gap-2 flex-wrap"):
                        if schema.is_base_schema:
                            ui.label("Base").classes(
                                "text-[10px] text-amber-200 px-2 py-0.5 rounded bg-amber-500/20"
                            )
                        if schema.applies_to:
                            ui.label(", ".join(item.value for item in schema.applies_to)).classes(
                                "text-[10px] text-slate-300 px-2 py-0.5 rounded bg-slate-800/60"
                            )
                    ui.label(schema.description).classes("text-xs text-slate-400 mt-1")

                    field_limit = 18
                    for field in schema.fields[:field_limit]:
                        required = "required" if field.required else "optional"
                        with ui.row().classes("items-center gap-2 text-[12px] mt-1"):
                            ui.label(field.name).classes("text-slate-200")
                            ui.label(field.type.value).classes(
                                "text-[10px] text-sky-200 px-1.5 py-0.5 rounded bg-sky-500/20"
                            )
                            ui.label(required).classes(
                                "text-[10px] text-slate-300 px-1.5 py-0.5 rounded bg-slate-700/60"
                            )
                            if field.extraction_hint:
                                ui.label(field.extraction_hint).classes(
                                    "text-[10px] text-slate-500 truncate"
                                )
                    if len(schema.fields) > field_limit:
                        ui.label(
                            f"+{len(schema.fields) - field_limit} more fields"
                        ).classes("text-[11px] text-slate-500 mt-1")

    with ui.card().classes("w-full bg-slate-900/60 border border-slate-800 text-slate-100"):
        with ui.row().classes("items-center justify-between w-full"):
            ui.label("FIA Schema Browser").classes("text-lg font-semibold")
            ui.label(f"{len(info_by_type)} document types").classes(
                "text-xs text-slate-400 px-2 py-0.5 rounded bg-slate-800/60"
            )

        ui.select(
            options=options,
            value=selected_type["value"],
            label="Document Type",
        ).classes("w-full mt-3").on_value_change(
            lambda e: (
                selected_type.__setitem__("value", str(e.value)),
                rebuild(),
            )
        )

        refs["details"] = ui.column().classes("w-full mt-2")

    rebuild()
