from __future__ import annotations

from datetime import datetime
from typing import Any, Callable, Dict, Iterator, Optional

from structlog import get_logger

from ..models.database import session_scope
from ..models.entities import WorkflowRun, WorkflowStatus, generate_id
from ..services.document_pipeline import DocumentPipeline, SummaryResult
from sqlmodel import select

logger = get_logger(__name__)


try:  # pragma: no cover - optional dependency
    from langgraph.checkpoint.memory import MemorySaver
    from langgraph.graph import END, StateGraph
except Exception:  # noqa: BLE001
    MemorySaver = None  # type: ignore[assignment]
    StateGraph = None  # type: ignore[assignment]
    END = "__end__"  # type: ignore[assignment]


def _summary_to_state(result: SummaryResult | None) -> Dict[str, Any]:
    if result is None:
        return {}
    return {
        "summary_text": result.summary_text,
        "highlights": result.highlights,
        "preview": result.preview,
        "word_count": result.word_count,
        "character_count": result.character_count,
        "metrics": result.metrics,
    }


class DocumentWorkflowService:
    """Orchestrates the document pipeline via LangGraph."""

    def __init__(self) -> None:
        self.pipeline = DocumentPipeline()
        self._graph = None
        self._checkpointer = MemorySaver() if MemorySaver else None
        self._notifier = None
        self._active_run_id: Optional[str] = None

    def _ensure_graph(self):
        if StateGraph is None:
            raise RuntimeError("LangGraph is not installed. Run `poetry add langgraph` to enable workflows.")
        if self._graph is not None:
            return self._graph

        builder = StateGraph(dict)

        builder.add_node("extract", self._extract_node)
        builder.add_node("await_review", self._await_review_node)
        builder.add_node("analyze", self._analyze_node)
        builder.add_node("schema_synthesis", self._schema_node)

        builder.set_entry_point("extract")
        builder.add_edge("extract", "await_review")
        builder.add_edge("await_review", "analyze")
        builder.add_edge("analyze", "schema_synthesis")
        builder.add_edge("schema_synthesis", END)

        self._graph = builder.compile(checkpointer=self._checkpointer)
        return self._graph

    # LangGraph node implementations -------------------------------------------------

    def _extract_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        document_id = state["document_id"]
        logger.info("Workflow extract node", document_id=document_id)
        summary = self.pipeline.generate_summary(document_id)
        state.update(
            {
                "summary": _summary_to_state(summary),
                "status": WorkflowStatus.AWAITING_REVIEW.value,
            }
        )
        return state

    def _await_review_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        state.setdefault("status", WorkflowStatus.AWAITING_REVIEW.value)
        return state

    def _analyze_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        document_id = state["document_id"]
        logger.info("Workflow analyze node", document_id=document_id)
        analysis = self.pipeline.run_full_analysis(
            document_id,
            workflow_run_id=self._active_run_id,
            notifier=self._notifier,
        )
        state.update(
            {
                "analysis": analysis.to_dict(),
                "status": WorkflowStatus.RUNNING.value,
            }
        )
        return state

    def _schema_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        state["status"] = WorkflowStatus.COMPLETED.value
        return state

    # Public API ---------------------------------------------------------------------

    def start(self, document_id: str) -> WorkflowRun:
        graph = self._ensure_graph()
        run_id = generate_id()
        config = {"configurable": {"thread_id": run_id}}
        initial_state = {"document_id": document_id}

        logger.info("Starting LangGraph workflow", document_id=document_id, run_id=run_id)
        for node, payload in self._stream_until(graph, initial_state, config, stop_nodes={"await_review"}):
            logger.debug("Workflow node completed", node=node, state_keys=list(payload.keys()))

        snapshot = graph.get_state(config)
        state_payload, checkpoint_payload = self._serialize_snapshot(snapshot)

        with session_scope() as session:
            workflow_run = WorkflowRun(
                document_id=document_id,
                langgraph_run_id=run_id,
                status=WorkflowStatus.AWAITING_REVIEW,
                current_node="await_review",
                state=state_payload,
                checkpoint=checkpoint_payload,
            )
            session.add(workflow_run)

        logger.info("Workflow paused for review", document_id=document_id, run_id=run_id)
        return workflow_run

    def resume(self, document_id: str, *, notifier: Optional[Callable[[Any, str], None]] = None) -> Optional[WorkflowRun]:
        graph = self._ensure_graph()
        self._notifier = notifier
        with session_scope() as session:
            workflow_run = session.exec(
                select(WorkflowRun)
                .where(WorkflowRun.document_id == document_id)
                .order_by(WorkflowRun.created_at.desc())
            ).first()
            if workflow_run is None:
                logger.warning("No workflow run found to resume", document_id=document_id)
                self._notifier = None
                return None
            run_id = workflow_run.langgraph_run_id
            workflow_run.status = WorkflowStatus.RUNNING
            workflow_run.current_node = "analyze"
            workflow_run.updated_at = datetime.utcnow()
            session.add(workflow_run)

        self._active_run_id = run_id
        try:
            config = {"configurable": {"thread_id": run_id}}
            logger.info("Resuming LangGraph workflow", document_id=document_id, run_id=run_id)
            for node, payload in self._stream_until(graph, None, config, stop_nodes={END}):
                logger.debug("Workflow node completed", node=node, state_keys=list(payload.keys()))

            snapshot = graph.get_state(config)
            with session_scope() as session:
                workflow_run = session.exec(
                    select(WorkflowRun).where(WorkflowRun.langgraph_run_id == run_id)
                ).one()
                state_payload, checkpoint_payload = self._serialize_snapshot(snapshot)
                workflow_run.state = state_payload
                workflow_run.checkpoint = checkpoint_payload
                workflow_run.status = WorkflowStatus.COMPLETED
                workflow_run.current_node = "schema_synthesis"
                workflow_run.resumed_at = datetime.utcnow()
                workflow_run.updated_at = workflow_run.resumed_at
                session.add(workflow_run)

            logger.info("Workflow completed", document_id=document_id, run_id=run_id)
            return workflow_run
        finally:
            self._notifier = None
            self._active_run_id = None

    # Internal helpers ---------------------------------------------------------------

    def _stream_until(
        self,
        graph,
        inputs: Optional[Dict[str, Any]],
        config: Dict[str, Any],
        *,
        stop_nodes: set[str],
    ) -> Iterator[tuple[str, Dict[str, Any]]]:
        stream = graph.stream(inputs, config=config)
        for event in stream:
            if isinstance(event, tuple) and len(event) == 2:
                node, payload = event
            elif isinstance(event, dict):
                node = (
                    event.get("node")
                    or event.get("name")
                    or event.get("stage")
                    or "unknown"
                )
                payload = event.get("state") or event.get("payload") or event
            else:
                logger.debug("Workflow stream event ignored", event_type=type(event).__name__)
                continue

            yield node, payload
            if node in stop_nodes:
                break

    @staticmethod
    def _serialize_snapshot(snapshot: Any | None) -> tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
        if snapshot is None:
            return {}, None

        state_payload = getattr(snapshot, "values", None) or {}

        checkpoint_payload: Optional[Dict[str, Any]] = None
        dict_fn = getattr(snapshot, "dict", None)
        if callable(dict_fn):
            try:
                checkpoint_payload = dict_fn()
            except Exception:  # noqa: BLE001
                checkpoint_payload = None

        if checkpoint_payload is None:
            checkpoint_payload = {
                "values": getattr(snapshot, "values", None),
                "config": getattr(snapshot, "config", None),
                "metadata": getattr(snapshot, "metadata", None),
            }

        return state_payload, checkpoint_payload
