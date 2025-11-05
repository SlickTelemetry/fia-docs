from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Literal

Lifecycle = Literal["started", "completed", "failed"]


@dataclass
class AgentRun:
    name: str
    status: str
    started_at: datetime = field(default_factory=lambda: datetime.utcnow())
    completed_at: Optional[datetime] = None
    inputs: Dict[str, Any] = field(default_factory=dict)
    outputs: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None

    def mark_complete(self, outputs: Optional[Dict[str, Any]] = None) -> None:
        if outputs:
            self.outputs.update(outputs)
        self.status = "completed"
        self.completed_at = datetime.utcnow()

    def mark_failed(self, error: str) -> None:
        self.status = "failed"
        self.completed_at = datetime.utcnow()
        self.error = error

    def to_payload(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "name": self.name,
            "status": self.status,
            "started_at": self.started_at.isoformat() + "Z",
        }
        if self.completed_at:
            payload["completed_at"] = self.completed_at.isoformat() + "Z"
        if self.inputs:
            payload["inputs"] = self.inputs
        if self.outputs:
            payload["outputs"] = self.outputs
        if self.error:
            payload["error"] = self.error
        return payload


class AgentOrchestrator:
    def __init__(
        self,
        *,
        notifier: Callable[[AgentRun, Lifecycle], None] | None = None,
    ) -> None:
        self._runs: List[AgentRun] = []
        self._notifier = notifier

    def _notify(self, run: AgentRun, lifecycle: Lifecycle) -> None:
        if self._notifier:
            try:
                self._notifier(run, lifecycle)
            except Exception:
                # Notifications must never break agent bookkeeping.
                pass

    def start_run(self, name: str, *, inputs: Optional[Dict[str, Any]] = None) -> AgentRun:
        run = AgentRun(name=name, status="running", inputs=inputs or {})
        self._runs.append(run)
        self._notify(run, "started")
        return run

    def add_completed_run(
        self,
        name: str,
        *,
        inputs: Optional[Dict[str, Any]] = None,
        outputs: Optional[Dict[str, Any]] = None,
    ) -> None:
        run = self.start_run(name, inputs=inputs)
        run.mark_complete(outputs=outputs)
        self._notify(run, "completed")

    def add_failed_run(
        self,
        name: str,
        *,
        inputs: Optional[Dict[str, Any]] = None,
        error: str,
    ) -> None:
        run = self.start_run(name, inputs=inputs)
        run.mark_failed(error)
        self._notify(run, "failed")

    def to_payload(self) -> List[Dict[str, Any]]:
        return [run.to_payload() for run in self._runs]
