"""Unit tests for the real LLM service classes with a stub transport.

They exercise prompt construction, JSON validation and result normalisation
without any network access.
"""

from __future__ import annotations

import asyncio
import json

import pytest

from app.models import Interview, InterviewEvaluation, InterviewMessage, InterviewQuestion
from app.services.evaluator import AnswerEvaluator
from app.services.interviewer import Interviewer
from app.services.llm_client import LLMClient, LLMError, _extract_json_object
from app.services.planner import InterviewPlanner
from app.services.reporter import ReportGenerator
from app.services.settings_service import LLMConfig


class StubClient:
    def __init__(self, response: str) -> None:
        self.response = response
        self.last_messages: list[dict[str, str]] = []

    async def chat(self, messages, **kwargs):  # noqa: ANN001
        self.last_messages = messages
        return self.response

    async def stream(self, messages, **kwargs):  # noqa: ANN001
        self.last_messages = messages
        for part in ["请说明", "具体实现", "与验证方式。"]:
            yield part


def make_interview(**overrides) -> Interview:
    data = {
        "job_title": "Python 后端工程师",
        "interview_mode": "comprehensive",
        "difficulty": "mid",
        "style": "standard",
        "total_questions": 2,
        "scope": ["Python"],
        "follow_up_limit": 2,
        "max_follow_up_depth": 2,
    }
    data.update(overrides)
    return Interview(**data)


def test_planner_normalizes_and_truncates():
    payload = {
        "strategy": "先基础后项目。",
        "focus_areas": ["Python"],
        "questions": [
            {
                "topic": "GIL",
                "dimension": "技术深度",
                "difficulty": "高级",
                "source": "resume",
                "objective": "验证并发理解",
                "question": "解释 GIL 对多线程的影响。",
                "key_points": ["定义", "影响"],
            },
            {
                "topic": "索引",
                "dimension": "不存在的维度",
                "difficulty": "mid",
                "source": "奇怪的来源",
                "objective": "验证数据库理解",
                "question": "如何优化慢查询?",
                "key_points": [],
            },
            {
                "topic": "多余的题",
                "dimension": "专业知识",
                "difficulty": "mid",
                "source": "general",
                "objective": "应被截断",
                "question": "这道题不应该出现。",
                "key_points": [],
            },
        ],
    }
    client = StubClient(json.dumps(payload, ensure_ascii=False))
    plan = asyncio.run(InterviewPlanner(client).plan(make_interview(total_questions=2)))
    assert len(plan.questions) == 2
    assert plan.questions[0].difficulty == "senior"
    assert plan.questions[1].dimension == "专业知识"
    assert plan.questions[1].source == "general"


def test_evaluator_keeps_decision_consistent():
    payload = {
        "answered": True,
        "score": 60,
        "accuracy": 3,
        "completeness": 3,
        "depth": 2,
        "logic": 3,
        "follow_up_worth": False,
        "decision": "follow_up",
    }
    client = StubClient(json.dumps(payload))
    question = InterviewQuestion(interview_id=1, sequence=1, question="为什么用索引?")
    result = asyncio.run(
        AnswerEvaluator(client).evaluate(
            make_interview(), question, [], "因为查询更快。"
        )
    )
    assert result.decision == "next"


def test_interviewer_prompt_carries_focus():
    client = StubClient("unused")
    question = InterviewQuestion(
        interview_id=1,
        sequence=2,
        question="如何设计缓存?",
        topic="缓存",
        dimension="工程实践",
        difficulty="mid",
        objective="验证一致性设计",
        key_points=["失效策略"],
    )
    async def collect():
        return [
            delta
            async for delta in Interviewer(client).stream_follow_up(
                make_interview(style="strict"), question, [], "缓存一致性", "回答过于笼统"
            )
        ]

    chunks = asyncio.run(collect())
    assert "".join(chunks)
    prompt = client.last_messages[-1]["content"]
    assert "缓存一致性" in prompt
    assert "严格" in prompt


def test_reporter_builds_reviews_without_nameerror():
    report_payload = {
        "overall_score": 77,
        "summary": "整体表现中等。",
        "strengths": ["表达清晰"],
        "weaknesses": ["深度不足"],
        "dimensions": {
            "professional": 80,
            "depth": 70,
            "project": 75,
            "expression": 80,
            "analysis": 70,
            "engineering": 65,
        },
        "improvement_plan": {
            "knowledge_points": ["GIL"],
            "retry_questions": [],
            "project_weaknesses": [],
            "next_training": [],
            "weekly_plan": ["复习 GIL"],
        },
        "question_reviews": [
            {
                "sequence": 1,
                "score": 75,
                "strengths": ["概念准确"],
                "gaps": ["缺少例子"],
                "reference_answer": "参考答案。",
                "knowledge_points": ["并发"],
                "suggestions": ["补充例子"],
            }
        ],
    }
    client = StubClient(json.dumps(report_payload, ensure_ascii=False))
    interview = make_interview(total_questions=1)
    question = InterviewQuestion(
        interview_id=1,
        sequence=1,
        question="解释 GIL。",
        topic="GIL",
        dimension="技术深度",
        difficulty="mid",
        source="general",
        objective="验证并发理解",
        key_points=["定义"],
    )
    message = InterviewMessage(
        interview_id=1,
        question_id=1,
        role="candidate",
        content="GIL 限制同一时刻只有一个线程执行字节码。",
        message_type="answer",
    )
    evaluation = InterviewEvaluation(
        interview_id=1,
        question_id=1,
        score=75,
        accuracy=4,
        completeness=3,
        depth=3,
        logic=4,
        weaknesses=["缺少例子"],
        raw_evaluation={"errors": []},
    )
    result = asyncio.run(
        ReportGenerator(client).generate(interview, [question], [message], [evaluation])
    )
    assert result.overall_score == 77
    assert len(result.question_reviews) == 1
    assert result.question_reviews[0].reference_answer == "参考答案。"
    assert result.dimensions.depth == 70


def test_llm_client_endpoint_and_json_extraction():
    client = LLMClient(
        LLMConfig(
            base_url="http://127.0.0.1:11434/v1/",
            api_key="",
            model="qwen",
            temperature=0.2,
        )
    )
    assert client.endpoint == "http://127.0.0.1:11434/v1/chat/completions"

    client2 = LLMClient(
        LLMConfig(
            base_url="https://api.deepseek.com",
            api_key="sk-x",
            model="deepseek-chat",
            temperature=0.2,
        )
    )
    assert client2.endpoint == "https://api.deepseek.com/v1/chat/completions"

    assert _extract_json_object('前缀 {"a": 1} 后缀') == {"a": 1}
    assert _extract_json_object("没有 JSON") is None


def test_llm_client_requires_configuration():
    client = LLMClient(LLMConfig(base_url="", api_key="", model="", temperature=0))
    with pytest.raises(LLMError):
        asyncio.run(client.chat([{"role": "user", "content": "hi"}]))
