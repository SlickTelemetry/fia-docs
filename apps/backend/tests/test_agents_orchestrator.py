from __future__ import annotations

from app.services.agents.orchestrator import AgentOrchestrator


def test_agent_orchestrator_notifier_emits_lifecycle_events():
    events: list[tuple[str, str]] = []

    def notifier(run, lifecycle: str) -> None:
        events.append((run.name, lifecycle))

    orchestrator = AgentOrchestrator(notifier=notifier)
    orchestrator.add_completed_run(
        "metadata_hint_agent",
        inputs={"blocks_evaluated": 4},
        outputs={"blocks_with_hints": 2},
    )

    assert ("metadata_hint_agent", "started") in events
    assert ("metadata_hint_agent", "completed") in events
