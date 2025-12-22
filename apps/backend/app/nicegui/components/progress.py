from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from nicegui import ui

from ..state import BatchSessionState, StageSnapshot


@dataclass
class StageInfo:
    key: str
    label: str
    description: str
    phase: int
    trigger: str


PIPELINE_STAGES: List[StageInfo] = [
    StageInfo(
        key="summary",
        label="Summary",
        description="Generates document summary and highlights",
        phase=1,
        trigger="Document added",
    ),
    StageInfo(
        key="ingestion",
        label="Ingestion",
        description="Validates and prepares document for analysis",
        phase=2,
        trigger="Analyze clicked",
    ),
    StageInfo(
        key="profiling",
        label="Profiling",
        description="Derives structure, runs analysis agents",
        phase=2,
        trigger="After ingestion",
    ),
    StageInfo(
        key="schema_synthesis",
        label="Schema Synthesis",
        description="Generates unified schema proposals",
        phase=3,
        trigger="Auto after analysis",
    ),
    StageInfo(
        key="extraction",
        label="Extraction",
        description="Extracts data using selected schemas",
        phase=4,
        trigger="Extract clicked",
    ),
]

PHASE_INFO: Dict[int, Dict[str, str]] = {
    1: {"name": "Ingestion & Summary", "color": "bg-violet-500/20 border-violet-500/50"},
    2: {"name": "Analysis", "color": "bg-sky-500/20 border-sky-500/50"},
    3: {"name": "Schema Synthesis", "color": "bg-amber-500/20 border-amber-500/50"},
    4: {"name": "Extraction", "color": "bg-emerald-500/20 border-emerald-500/50"},
}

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


def to_percent(value: float | int | None) -> float | None:
    if value is None:
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    percent = numeric * 100 if numeric <= 1 else numeric
    return max(0.0, min(100.0, percent))


def _group_stages_by_phase() -> Dict[int, List[StageInfo]]:
    grouped: Dict[int, List[StageInfo]] = {}
    for stage in PIPELINE_STAGES:
        if stage.phase not in grouped:
            grouped[stage.phase] = []
        grouped[stage.phase].append(stage)
    return grouped


def render_progress_panel(state: BatchSessionState):
    stage_cards: List[StageCard] = []
    stages_by_phase = _group_stages_by_phase()

    with ui.element("div").classes("w-full"):
        with ui.card().classes(
            "w-full bg-slate-900/60 border border-slate-800 text-slate-100"
        ).style("width: 100% !important; max-width: 100% !important;"):
            ui.label("Pipeline Progress").classes("text-lg font-semibold")
            ui.label("Track document processing through each phase").classes(
                "text-sm text-slate-400 mb-2"
            )

            # Grid layout: 2 columns for phases
            with ui.element("div").classes(
                "grid grid-cols-1 lg:grid-cols-2 gap-4 mt-4 w-full"
            ).style("width: 100%;"):
                for phase_num in sorted(stages_by_phase.keys()):
                    phase_data = PHASE_INFO[phase_num]
                    phase_stages = stages_by_phase[phase_num]

                    with ui.element("div").classes("flex flex-col w-full"):
                        # Phase header
                        with ui.element("div").classes(
                            f"px-3 py-2 rounded-t border {phase_data['color']}"
                        ):
                            with ui.row().classes("items-center gap-2"):
                                ui.label(f"Phase {phase_num}").classes(
                                    "text-xs font-bold text-slate-300"
                                )
                                ui.label(phase_data["name"]).classes("text-sm font-semibold")

                        # Stage cards in this phase
                        with ui.element("div").classes(
                            "flex flex-col gap-2 p-2 bg-slate-950/30 border border-t-0 border-slate-800 rounded-b flex-1"
                        ):
                            for stage_info in phase_stages:
                                card = StageCard(stage_info)
                                card.render()
                                stage_cards.append(card)

            def refresh_stage_cards() -> None:
                for card in stage_cards:
                    card.update(state.stage_snapshots.get(card.stage_info.key))

            ui.timer(1.5, refresh_stage_cards)


class StageCard:
    def __init__(self, stage_info: StageInfo) -> None:
        self.stage_info = stage_info
        self._progress = None
        self._status = None
        self._message = None
        self._percent = None
        self._progress_height_class = "h-2"
        self._base_progress_classes = f"{self._progress_height_class} rounded-full bg-slate-800"
        self._base_status_classes = "text-xs"

    def render(self) -> None:
        with ui.element("div").classes(
            "bg-slate-950/40 border border-slate-800 rounded-lg p-3"
        ):
            # Header row: label + trigger + percent
            with ui.row().classes("items-center justify-between w-full"):
                with ui.row().classes("items-center gap-2 min-w-0 flex-1"):
                    ui.label(self.stage_info.label).classes("text-sm font-semibold")
                    ui.label(f"({self.stage_info.trigger})").classes(
                        "text-[10px] text-slate-500"
                    )
                self._percent = ui.label("0%").classes("text-xs text-slate-300 shrink-0")

            # Description
            ui.label(self.stage_info.description).classes(
                "text-[11px] text-slate-400 mt-1"
            )

            # Progress bar
            self._progress = ui.linear_progress(value=0).classes(
                f"{self._base_progress_classes} w-full mt-2"
            )

            # Status + message row
            with ui.row().classes("items-center justify-between w-full mt-1"):
                self._status = ui.label("Pending").classes("text-[11px] text-slate-400")
                self._message = (
                    ui.label("Waiting...")
                    .classes("text-[11px] text-slate-500 truncate max-w-[140px]")
                )

    def update(self, snapshot: StageSnapshot | None) -> None:
        if not self._progress or not self._status or not self._message:
            return
        if snapshot is None:
            self._progress.value = 0
            self._progress.classes(replace=self._base_progress_classes)
            self._status.text = "Pending"
            self._status.classes(replace=f"{self._base_status_classes} text-slate-400")
            self._message.text = "Waiting..."
            if self._percent:
                self._percent.text = "0%"
            return

        status = snapshot.status or "pending"
        raw_value = snapshot.progress or 0
        percent_value = to_percent(raw_value) or 0.0
        normalized = percent_value / 100
        self._progress.value = max(0.0, min(1.0, normalized))
        self._progress.classes(
            replace=f"{self._progress_height_class} rounded-full {BAR_COLORS.get(status, 'bg-slate-700')}"
        )
        if self._percent:
            self._percent.text = f"{round(percent_value)}%"
        self._status.text = status.replace("_", " ").title()
        self._status.classes(
            replace=f"text-[11px] {STATUS_COLORS.get(status, 'text-slate-400')}"
        )
        self._message.text = snapshot.message or "Update received"
