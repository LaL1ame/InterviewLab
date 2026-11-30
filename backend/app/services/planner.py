"""InterviewPlanner: turns resume + JD + config into a validated plan."""

from __future__ import annotations

from ..models import Interview
from ..prompts import PLANNER_SYSTEM
from ..schemas import InterviewPlan, PlannedQuestion
from .context import (
    DIFFICULTY_LABELS,
    MODE_LABELS,
    STYLE_LABELS,
    interview_brief,
    jd_excerpt,
    label,
    resume_excerpt,
)
from .llm_client import LLMClient, LLMError, chat_json

ALLOWED_DIMENSIONS = [
    "专业知识",
    "技术深度",
    "项目理解",
    "逻辑表达",
    "问题分析",
    "工程实践",
]
ALLOWED_SOURCES = {"resume", "jd", "general", "project"}


def _normalize_difficulty(value: str, default: str) -> str:
    mapping = {
        "junior": "junior",
        "mid": "mid",
        "senior": "senior",
        "初级": "junior",
        "中级": "mid",
        "高级": "senior",
        "easy": "junior",
        "hard": "senior",
    }
    return mapping.get(str(value).strip().lower(), default)


def _normalize_question(item: PlannedQuestion, default_difficulty: str) -> PlannedQuestion:
    dimension = item.dimension if item.dimension in ALLOWED_DIMENSIONS else "专业知识"
    source = item.source if item.source in ALLOWED_SOURCES else "general"
    return item.model_copy(
        update={
            "difficulty": _normalize_difficulty(item.difficulty, default_difficulty),
            "dimension": dimension,
            "source": source,
            "question": " ".join(item.question.split()),
        }
    )


class InterviewPlanner:
    def __init__(self, client: LLMClient) -> None:
        self.client = client

    def _messages(self, interview: Interview) -> list[dict[str, str]]:
        scope = "、".join(interview.scope) if interview.scope else "与岗位相关的通用技术范围"
        user = f"""面试配置:
{interview_brief(interview)}
考察范围:{scope}

岗位 JD:
{jd_excerpt(interview)}

候选人简历:
{resume_excerpt(interview)}

请生成恰好 {interview.total_questions} 道面试题,按建议提问顺序排列。
难度使用 junior/mid/senior;来源使用 resume/jd/general/project;
dimension 从 [专业知识, 技术深度, 项目理解, 逻辑表达, 问题分析, 工程实践] 中选择。
只输出 JSON 对象。"""
        return [
            {"role": "system", "content": PLANNER_SYSTEM},
            {"role": "user", "content": user},
        ]

    async def plan(self, interview: Interview) -> InterviewPlan:
        plan = await chat_json(
            self.client,
            self._messages(interview),
            InterviewPlan,
            attempts=2,
            temperature=0.6,
            max_tokens=4000,
        )
        questions = [
            _normalize_question(item, interview.difficulty)
            for item in plan.questions
            if item.question.strip()
        ]
        if not questions:
            raise LLMError("面试计划生成失败:模型没有返回有效问题。")
        questions = questions[: interview.total_questions]
        return plan.model_copy(
            update={
                "questions": questions,
                "strategy": " ".join(plan.strategy.split()),
            }
        )


__all__ = ["InterviewPlanner", "label", "MODE_LABELS", "STYLE_LABELS", "DIFFICULTY_LABELS"]
