"""Facade that routers depend on.  Tests override ``get_ai_service``."""

from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Interview, InterviewEvaluation, InterviewMessage, InterviewQuestion
from ..schemas import EvaluationResult, InterviewPlan, ReportResult
from .evaluator import AnswerEvaluator
from .interviewer import Interviewer
from .llm_client import LLMClient
from .planner import InterviewPlanner
from .reporter import ReportGenerator
from .settings_service import get_llm_config, is_llm_ready


class AIService:
    """Single seam between HTTP layer and model providers."""

    def __init__(self, client: LLMClient) -> None:
        self.client = client
        self.planner = InterviewPlanner(client)
        self.interviewer = Interviewer(client)
        self.evaluator = AnswerEvaluator(client)
        self.reporter = ReportGenerator(client)

    async def plan(self, interview: Interview) -> InterviewPlan:
        return await self.planner.plan(interview)

    async def evaluate(
        self,
        interview: Interview,
        question: InterviewQuestion,
        history: list[InterviewMessage],
        answer: str,
    ) -> EvaluationResult:
        return await self.evaluator.evaluate(interview, question, history, answer)

    def stream_follow_up(
        self,
        interview: Interview,
        question: InterviewQuestion,
        history: list[InterviewMessage],
        focus: str,
        reason: str = "",
    ) -> AsyncIterator[str]:
        return self.interviewer.stream_follow_up(
            interview, question, history, focus, reason
        )

    async def generate_report(
        self,
        interview: Interview,
        questions: list[InterviewQuestion],
        messages: list[InterviewMessage],
        evaluations: list[InterviewEvaluation],
    ) -> ReportResult:
        return await self.reporter.generate(interview, questions, messages, evaluations)


def get_ai_service(db: Session = Depends(get_db)) -> AIService:
    config = get_llm_config(db)
    if not is_llm_ready(config):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "LLM_NOT_CONFIGURED",
                "message": "尚未配置 LLM 服务。请先到「设置」填写 API Base URL、API Key 和模型名称。",
            },
        )
    return AIService(LLMClient(config))
