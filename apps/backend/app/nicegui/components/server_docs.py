from __future__ import annotations

import asyncio
from typing import Awaitable, Callable, List

from nicegui import ui
from nicegui.events import ValueChangeEventArguments

from ..backend import backend_client
from ..config import INTERVALS
from ..state import BatchSessionState, ServerDocumentNode


def render_server_documents(state: BatchSessionState, ensure_batch: Callable[[], Awaitable[str]]):
    tree_holder: dict[str, ui.tree] = {}
    status_label_holder: dict[str, ui.label] = {}
    tree_timer_holder: dict[str, ui.timer] = {}

    ui.add_css(
        """
        .doc-tree .q-tree__label {
            white-space: normal;
            word-break: break-word;
            overflow-wrap: anywhere;
        }
        .doc-tree .q-tree__node-header {
            align-items: flex-start;
        }
        """
    )

    async def refresh_tree() -> None:
        try:
            data = await backend_client.list_server_documents()
            state.update_server_tree(data.entries)
            tree = tree_holder.get("tree")
            if tree is not None:
                tree._props['nodes'] = _serialize_nodes(data.entries)
                tree.update()
                tree.collapse()
                tree.untick()
                if state.selected_server_paths:
                    tree.tick(list(state.selected_server_paths))
            state.server_status_message = None
            _update_status_label()
        except Exception as exc:  # noqa: BLE001
            state.server_status_message = f"Failed to load server documents: {exc}"
            _update_status_label()

    async def ingest_selected() -> None:
        if not state.selected_server_paths:
            state.server_status_message = "Select at least one document."
            _update_status_label()
            return
        paths = list(state.selected_server_paths)
        try:
            batch_id = await ensure_batch()
            await backend_client.ingest_server_documents(batch_id, paths)
            state.server_status_message = f"Queued {len(paths)} document(s) from server."
            state.selected_server_paths.clear()
            tree = tree_holder.get("tree")
            if tree is not None:
                tree.untick()
        except Exception as exc:  # noqa: BLE001
            state.server_status_message = str(exc)
        _update_status_label()

    def handle_selection(event: ValueChangeEventArguments) -> None:
        values = event.value or []
        state.selected_server_paths = set(values)

    def toggle_auto_refresh(active: bool) -> None:
        state.auto_refresh_server_docs = active
        tree_timer = tree_timer_holder.get("timer")
        if tree_timer is not None:
            tree_timer.active = active
        if active:
            asyncio.create_task(refresh_tree())

    def _update_status_label() -> None:
        label = status_label_holder.get("label")
        if label is not None:
            label.text = state.server_status_message or ""

    with ui.card().classes("w-full min-w-0 bg-slate-900/60 border border-slate-800 text-slate-100 h-full"):
        with ui.row().classes("items-center justify-between w-full"):
            ui.label("Server Documents").classes("text-lg font-semibold")
            ui.button(icon="refresh", on_click=refresh_tree).props("flat round dense")
        with ui.row().classes("items-center justify-between w-full mt-2"):
            ui.button(
                "Analyze Selected",
                on_click=ingest_selected,
            ).classes("bg-emerald-500 text-slate-950 font-semibold")
            ui.switch("Auto-refresh", value=state.auto_refresh_server_docs).on_value_change(
                lambda e: toggle_auto_refresh(bool(e.value))
            )
        ui.separator().classes("my-3")
        tree = ui.tree([], tick_strategy="leaf").classes(
            "doc-tree w-full max-w-full overflow-hidden text-left text-sm bg-slate-950/60 rounded-lg p-2"
        )
        tree.on_tick(handle_selection)
        tree_holder["tree"] = tree
        status_label_holder["label"] = ui.label(state.server_status_message or "").classes(
            "text-xs text-slate-400 mt-2"
        )

        tree_timer = ui.timer(
            INTERVALS.server_docs,
            lambda: asyncio.create_task(refresh_tree()),
            active=False,
        )
        tree_timer.active = state.auto_refresh_server_docs
        tree_timer_holder["timer"] = tree_timer

        ui.timer(2, _update_status_label)
        asyncio.create_task(refresh_tree())


def _serialize_nodes(nodes: List[ServerDocumentNode]) -> List[dict]:
    serialized: List[dict] = []
    for node in nodes:
        entry = {
            "id": node.path,
            "label": node.name,
            "selectable": not node.is_dir,
        }
        if node.is_dir:
            entry["children"] = _serialize_nodes(node.children or [])
        serialized.append(entry)
    return serialized
