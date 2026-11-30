"""Test fixtures.  The LLM layer is replaced with a deterministic fake so the
suite never touches a real provider or costs money."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path

TEST_DATA_DIR = Path(tempfile.mkdtemp(prefix="interviewlab-test-"))
os.environ["INTERVIEWLAB_DATA_DIR"] = str(TEST_DATA_DIR)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Interview, InterviewMessage, InterviewQuestion  # noqa: E402
from app.schemas import (  # noqa: E402
    EvaluationResult,
    ImprovementPlan,
    InterviewPlan,
    PlannedQuestion,
    QuestionReview,
    ReportDimensions,
    ReportResult,
)
from app.services.ai import get_ai_service  # noqa: E402
from app.services.llm_client import LLMError  # noqa: E402


class FakeAI:
    """Deterministic replacement for AIService."""

    def __init__(self) -> None:
        self.fail_report = False

    async def plan(self, interview: Interview) -> InterviewPlan:
        count = interview.total_questions
        return InterviewPlan(
            strategy="围绕岗位基础与项目经历递进提问。",
            focus_areas=["Python", "项目经历"],
            questions=[
                PlannedQuestion(
                    topic=f"Python 主题 {index}",
                    dimension="专业知识" if index % 2 else "工程实践",
                    difficulty=interview.difficulty,
                    source="general" if index % 2 else "resume",
                    objective=f"验证候选人的第 {index} 项能力",
                    question=f"请说明 Python 中第 {index} 个关键概念,并结合场景说明你的用法。",
                    key_points=["概念定义", "使用场景", "常见误区"],
                )
                for index in range(1, count + 1)
            ],
        )

    async def evaluate(
        self,
        interview: Interview,
        question: InterviewQuestion,
        history: list[InterviewMessage],
        answer: str,
    ) -> EvaluationResult:
        if "[失败]" in answer:
            raise LLMError("模拟评估失败")
        follow = "[追问]" in answer and question.follow_up_count < 2
        if "[不会]" in answer:
            return EvaluationResult(
                answered=False,
                score=15,
                accuracy=1,
                completeness=1,
                depth=1,
                logic=2,
                key_gaps=["未掌握该知识点"],
                follow_up_worth=False,
                decision="next",
            )
        return EvaluationResult(
            answered=True,
            score=82 if follow else 75,
            accuracy=4,
            completeness=4,
            depth=3,
            logic=4,
            key_points_hit=["说明了概念", "给出了场景"],
            key_gaps=["缺少性能取舍"],
            follow_up_worth=follow,
            follow_up_reason="回答可以继续深入" if follow else "",
            follow_up_focus="具体的实现细节与取舍" if follow else "",
            decision="follow_up" if follow else "next",
        )

    async def stream_follow_up(
        self,
        interview: Interview,
        question: InterviewQuestion,
        history: list[InterviewMessage],
        focus: str,
        reason: str = "",
    ) -> AsyncIterator[str]:
        for part in ["你能具体说明", "这里的实现细节", "和取舍吗?"]:
            yield part

    async def generate_report(
        self,
        interview: Interview,
        questions: list[InterviewQuestion],
        messages: list[InterviewMessage],
        evaluations,
    ) -> ReportResult:
        if self.fail_report:
            raise LLMError("模拟报告失败")
        return ReportResult(
            overall_score=78,
            summary="候选人对基础概念掌握较好,但在性能取舍与工程细节上仍有提升空间。",
            strengths=["基础扎实", "表达清晰"],
            weaknesses=["深度不足", "缺少量化验证"],
            dimensions=ReportDimensions(
                professional=82, depth=70, project=74, expression=85, analysis=76, engineering=68
            ),
            improvement_plan=ImprovementPlan(
                knowledge_points=["Python GIL"],
                retry_questions=["解释 GIL 对多线程的影响"],
                project_weaknesses=["缺少压测数据"],
                next_training=["项目拷打"],
                weekly_plan=["Day1 复习 GIL", "Day2 手写并发示例"],
            ),
            question_reviews=[
                QuestionReview(
                    sequence=question.sequence,
                    score=80,
                    strengths=["概念准确"],
                    gaps=["未涉及边界情况"],
                    reference_answer=f"第 {question.sequence} 题的参考答案要点……",
                    knowledge_points=["并发", "内存模型"],
                    suggestions=["结合源码定位"],
                )
                for question in questions
            ],
        )


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in text.strip().split("\n\n"):
        if not block.strip():
            continue
        name = ""
        data_lines: list[str] = []
        for line in block.splitlines():
            if line.startswith("event: "):
                name = line[len("event: ") :]
            elif line.startswith("data: "):
                data_lines.append(line[len("data: ") :])
        payload = json.loads("\n".join(data_lines)) if data_lines else {}
        events.append((name, payload))
    return events


def _reset_storage() -> None:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    uploads = TEST_DATA_DIR / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    for leftover in uploads.glob("*"):
        if leftover.is_file():
            leftover.unlink()


@pytest.fixture()
def client():
    _reset_storage()
    app = create_app()
    fake = FakeAI()
    app.dependency_overrides[get_ai_service] = lambda: fake
    with TestClient(app) as test_client:
        test_client.fake_ai = fake  # type: ignore[attr-defined]
        yield test_client


@pytest.fixture()
def plain_client():
    """App without a fake AI and without configured LLM credentials."""
    _reset_storage()
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def created_interview(client):
    response = client.post(
        "/api/interviews",
        json={
            "job_title": "Python 后端工程师",
            "candidate_name": "测试候选人",
            "total_questions": 3,
            "difficulty": "mid",
            "style": "standard",
            "interview_mode": "comprehensive",
            "scope": ["Python", "FastAPI"],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()
