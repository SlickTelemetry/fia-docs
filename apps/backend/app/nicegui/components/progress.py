from __future__ import annotations

from typing import Dict

from nicegui import ui

from ..state import BatchSessionState, StageSnapshot

STAGES = [
    "summary",
    "ingestion",
    "profiling",
    "schema_synthesis",
    "extraction",
    "consolidation",
]

STATUS_COLORS: Dict[str, str] = {
    "pending": "text-slate-400",
    "processing": "text-sky-400",
    "retrying": "text-amber-400",
    "completed": "text-emerald-400",
    "failed": "text-rose-400",
}

BAR_COLORS: Dict[str, str] = {
    "pending": "bg-slate-700",
    "processing": "bg-sky-500",
    "retrying": "bg-amber-500",
    "completed": "bg-emerald-500",
    "failed": "bg-rose-500",
}


def render_progress_panel(state: BatchSessionState):
    stage_cards = [StageCard(stage) for stage in STAGES]

    with ui.card().classes("w-full bg-slate-900/60 border border-slate-800 text-slate-100"):
        ui.label("Pipeline Progress").classes("text-lg font-semibold")
        with ui.element("div").classes("grid grid-cols-1 lg:grid-cols-2 gap-3 mt-4 w-full"):
            for card in stage_cards:
                card.render()
        ui.separator().classes("my-4")
        ui.label("Live Event Stream").classes("text-base font-semibold")
        event_container = ui.column().classes(
            "max-h-64 overflow-y-auto divide-y divide-slate-800 border border-slate-800 rounded-lg bg-slate-950/40"
        )

        def refresh_events() -> None:
            event_container.clear()
            events = list(state.progress_events)
            if not events:
                with event_container:
                    ui.label("Waiting for updates from the pipeline...").classes(
                        "text-sm text-slate-500 px-4 py-3"
                    )
                return
            for event in reversed(events):
                status = getattr(event, "status", event.get("status", "pending"))
                stage = getattr(event, "stage", event.get("stage", "stage"))
                message = getattr(event, "message", event.get("message", "Stage update"))
                timestamp = getattr(event, "timestamp", event.get("timestamp"))
                progress = getattr(event, "progress", event.get("progress"))
                with event_container:
                    with ui.row().classes("w-full items-start justify-between px-4 py-2 text-xs gap-3"):
                        with ui.column().classes("min-w-0"):
                            ui.label(stage.replace("_", " ").title()).classes("text-slate-200 font-semibold")
                            ui.label(message).classes("text-slate-400 truncate")
                        detail = f"{status or 'pending'}"
                        if isinstance(progress, (int, float)):
                            detail += f" · {round(progress)}%"
                        ui.label(detail).classes(
                            STATUS_COLORS.get(status or "pending", "text-slate-500")
                        )
                        ui.label(timestamp or "—").classes("text-[11px] text-slate-500")

        def refresh_stage_cards() -> None:
            for card in stage_cards:
                card.update(state.stage_snapshots.get(card.stage))
            refresh_events()

        ui.timer(1.5, refresh_stage_cards)


class StageCard:
    def __init__(self, stage: str) -> None:
        self.stage = stage
        self._progress = None
        self._status = None
        self._message = None
        self._base_progress_classes = "h-2 mt-2 rounded-full bg-slate-800"
        self._base_status_classes = "text-xs"

    def render(self) -> None:
        with ui.card().classes("bg-slate-950/40 border border-slate-800"):
            ui.label(self.stage.replace("_", " ").title()).classes("text-sm font-semibold")
            self._progress = ui.linear_progress(value=0).classes(self._base_progress_classes)
            self._status = ui.label("Pending").classes("text-xs text-slate-400 mt-1")
            self._message = ui.label("Waiting for events...").classes("text-xs text-slate-500")

    def update(self, snapshot: StageSnapshot | None) -> None:
        if not self._progress or not self._status or not self._message:
            return
        if snapshot is None:
            self._progress.value = 0
            self._progress.classes(replace=self._base_progress_classes)
            self._status.text = "Pending"
            self._status.classes(replace=f"{self._base_status_classes} text-slate-400 mt-1")
            self._message.text = "Waiting for events..."
            return
        status = snapshot.status or "pending"
        value = snapshot.progress or 0
        normalized = value / 100 if value > 1 else value
        self._progress.value = max(0.0, min(1.0, normalized))
        self._progress.classes(
            replace=f"h-2 mt-2 rounded-full {BAR_COLORS.get(status, 'bg-slate-700')}"
        )
        self._status.text = status.replace("_", " ").title()
        self._status.classes(
            replace=f"text-xs {STATUS_COLORS.get(status, 'text-slate-400')} mt-1"
        )
        self._message.text = snapshot.message or "Update received"
