from __future__ import annotations

from nicegui import ui

from ..state import BatchSessionState


def render_recent_activity(state: BatchSessionState):
    with ui.card().classes("w-full min-w-0 bg-slate-900/60 border border-slate-800 text-slate-100 h-full"):
        ui.label("Recent Activity").classes("text-lg font-semibold")
        ui.label("Live feed for the active batch.").classes("text-sm text-slate-400")
        event_list = ui.column().classes(
            "mt-4 max-h-[28rem] overflow-y-auto divide-y divide-slate-800 border border-slate-800 rounded-lg bg-slate-950/40"
        )

        def refresh() -> None:
            event_list.clear()
            events = list(state.progress_events)
            if not events:
                with event_list:
                    ui.label("Waiting for pipeline events...").classes(
                        "text-sm text-slate-500 px-4 py-3"
                    )
                return
            for event in reversed(events[-30:]):
                stage = getattr(event, "stage", event.get("stage", "stage"))
                status = getattr(event, "status", event.get("status", "pending"))
                message = getattr(event, "message", event.get("message", "Stage update"))
                timestamp = getattr(event, "timestamp", event.get("timestamp"))
                doc = getattr(event, "documentId", event.get("documentId"))
                with event_list:
                    with ui.row().classes("w-full items-start justify-between px-4 py-2 text-xs gap-3"):
                        with ui.column().classes("min-w-0"):
                            ui.label(stage.replace("_", " ").title()).classes("text-slate-200 font-medium")
                            ui.label(message).classes("text-slate-500 truncate")
                            if doc:
                                ui.label(f"Doc {doc}").classes("text-[11px] text-slate-500")
                        ui.label(status.title()).classes("text-[11px] text-slate-400")
                        ui.label(timestamp or "—").classes("text-[11px] text-slate-500")

        ui.timer(1.5, refresh)
