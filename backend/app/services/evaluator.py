"""AnswerEvaluator: hidden scoring used only to drive the state machine."""

from __future__ import annotations

from ..models import Interview, InterviewMessage, InterviewQuestion
from ..prompts import EVALUATOR_SYSTEM
from ..schemas import EvaluationResult
from .context import format_question_context, format_transcript, interview_brief
from .llm_client import LLMClient, chat_json


class AnswerEvaluator:
    def __init__(self, client: LLMClient) -> None:
        self.client = client

    def _messages(
        self,
        interview: Interview,
        question: InterviewQuestion,
        history: list[InterviewMessage],
        answer: str,
    ) -> list[dict[str, str]]:
        user = f"""面试背景:
{interview_brief(interview)}

{format_question_context(question)}

最近对话(按时间顺序):
{format_transcript(history, limit=10, per_message=600)}

候选人本轮回答:
{answer}

请只输出评估 JSON。"""
        return [
            {"role": "system", "content": EVALUATOR_SYSTEM},
            {"role": "user", "content": user},
        ]

    async def evaluate(
        self,
        interview: Interview,
        question: InterviewQuestion,
        history: list[InterviewMessage],
        answer: str,
    ) -> EvaluationResult:
        result = await chat_json(
            self.client,
            self._messages(interview, question, history, answer),
            EvaluationResult,
            attempts=2,
            temperature=0.0,
            max_tokens=900,
        )
        # Keep the decision field consistent with the evidence.
        if result.decision == "follow_up" and not result.follow_up_worth:
            result = result.model_copy(update={"decision": "next"})
        return result
