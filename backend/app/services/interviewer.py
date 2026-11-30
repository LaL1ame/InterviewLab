"""Interviewer: streams the follow-up question produced by the LLM."""

from __future__ import annotations

from collections.abc import AsyncIterator

from ..models import Interview, InterviewMessage, InterviewQuestion
from ..prompts import INTERVIEWER_SYSTEM
from .context import STYLE_LABELS, format_question_context, format_transcript, interview_brief, label
from .llm_client import LLMClient


class Interviewer:
    def __init__(self, client: LLMClient) -> None:
        self.client = client

    def _messages(
        self,
        interview: Interview,
        question: InterviewQuestion,
        history: list[InterviewMessage],
        focus: str,
        reason: str,
    ) -> list[dict[str, str]]:
        style = label(STYLE_LABELS, interview.style)
        extra = ""
        if interview.style == "strict":
            extra = (
                "\n(严格风格)可以要求候选人对模糊、缺乏证据或过于笼统的说法给出具体证据,"
                "但不要人身攻击或使用负面情绪化表达。"
            )
        elif interview.style == "friendly":
            extra = "\n(友好风格)语气可以更自然一些,但依然不能提示答案或评价回答。"
        user = f"""面试背景:
{interview_brief(interview)}

{format_question_context(question)}

最近对话:
{format_transcript(history, limit=12)}

本次需要追问的可深入点:{focus or '回答中存在需要核实的细节'}
判断原因:{reason or '需要进一步确认候选人的真实掌握程度'}

请只输出这一句追问。{extra}"""
        return [
            {"role": "system", "content": INTERVIEWER_SYSTEM.format(style=style)},
            {"role": "user", "content": user},
        ]

    async def stream_follow_up(
        self,
        interview: Interview,
        question: InterviewQuestion,
        history: list[InterviewMessage],
        focus: str,
        reason: str = "",
    ) -> AsyncIterator[str]:
        async for delta in self.client.stream(
            self._messages(interview, question, history, focus, reason),
            temperature=0.65,
            max_tokens=400,
        ):
            yield delta
