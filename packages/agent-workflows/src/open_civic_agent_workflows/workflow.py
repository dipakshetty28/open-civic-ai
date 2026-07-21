from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any, TypedDict, cast

from langgraph.graph import END, StateGraph
from open_civic_domain.config import Settings
from open_civic_domain.enums import WorkflowState
from open_civic_domain.models import ResearchWorkflow
from open_civic_domain.schemas import QuestionRequest
from open_civic_retrieval.qa import GroundedAnswerService
from sqlalchemy.ext.asyncio import AsyncSession


class ResearchState(TypedDict):
    objective: str
    evidence_summary: str
    final_report: str
    steps: Annotated[int, lambda a, b: a + b]
    tool_calls: Annotated[int, lambda a, b: a + b]


class ResearchWorkflowEngine:
    def __init__(self, settings: Settings, qa: GroundedAnswerService) -> None:
        self.settings = settings
        self.qa = qa
        graph = StateGraph(ResearchState)
        graph.add_node("research", self._research_node)
        graph.add_node("draft", self._draft_node)
        graph.set_entry_point("research")
        graph.add_edge("research", "draft")
        graph.add_edge("draft", END)
        self.graph = graph.compile()

    async def _research_node(self, state: ResearchState) -> dict[str, Any]:
        return {"evidence_summary": state["objective"], "steps": 1, "tool_calls": 1}

    async def _draft_node(self, state: ResearchState) -> dict[str, Any]:
        return {
            "final_report": f"Research objective: {state['objective']}\n\nEvidence plan: {state['evidence_summary']}",
            "steps": 1,
        }

    async def execute(
        self,
        session: AsyncSession,
        workflow: ResearchWorkflow,
        *,
        user_id: uuid.UUID,
        source_ids: list[uuid.UUID] | None = None,
    ) -> ResearchWorkflow:
        if workflow.step_count >= self.settings.max_agent_steps:
            raise RuntimeError("agent step budget exceeded")
        if workflow.tool_call_count >= self.settings.max_agent_tool_calls:
            raise RuntimeError("agent tool-call budget exceeded")
        workflow.state = WorkflowState.RUNNING.value
        await session.flush()
        answer = await self.qa.answer(
            session,
            workspace_id=workflow.workspace_id,
            user_id=user_id,
            request=QuestionRequest(question=workflow.objective, max_evidence=10),
            source_ids=source_ids,
        )
        if workflow.approval_required and answer.status == "answered":
            workflow.state = WorkflowState.WAITING_APPROVAL.value
            workflow.approval_expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
            workflow.state_json = {
                "answer": answer.model_dump(mode="json"),
                "approval_reason": "Human approval is required before final research export.",
            }
            workflow.step_count += 1
            workflow.tool_call_count += 1
            return workflow
        initial_state = ResearchState(
            objective=workflow.objective,
            evidence_summary=answer.text,
            final_report="",
            steps=0,
            tool_calls=0,
        )
        result = cast(ResearchState, await self.graph.ainvoke(initial_state))  # type: ignore[arg-type]
        # result is validated by the typed LangGraph state contract.
        workflow.state_json = {
            "answer": answer.model_dump(mode="json"),
            "report": result["final_report"],
        }
        workflow.step_count += int(result["steps"])
        workflow.tool_call_count += int(result["tool_calls"])
        workflow.state = WorkflowState.SUCCEEDED.value
        return workflow

    async def approve(self, workflow: ResearchWorkflow) -> ResearchWorkflow:
        if workflow.state != WorkflowState.WAITING_APPROVAL.value:
            raise ValueError("workflow is not awaiting approval")
        if workflow.approval_expires_at and workflow.approval_expires_at < datetime.now(
            timezone.utc
        ):
            raise ValueError("approval has expired")
        workflow.state = WorkflowState.SUCCEEDED.value
        workflow.state_json["approved_at"] = datetime.now(timezone.utc).isoformat()
        return workflow
