"""ReportGenerator: evidence-based report from the full interview record."""

from __future__ import annotations

from ..models import Interview, InterviewEvaluation, InterviewMessage, InterviewQuestion
from ..prompts import REPORTER_SYSTEM
from ..schemas import QuestionReview, ReportResult
from .context import DIFFICULTY_LABELS, MODE_LABELS, STYLE_LABELS, format_transcript, interview_brief, label
from .llm_client import LLMClient, chat_json


def _clamp(value: int) -> int:
    return max(0, min(100, int(value)))


class ReportGenerator:
    def __init__(self, client: LLMClient) -> None:
        self.client = client

    def _records(
        self,
        questions: list[InterviewQuestion],
        messages: list[InterviewMessage],
        evaluations: list[InterviewEvaluation],
    ) -> str:
        blocks: list[str] = []
        for question in questions:
            related = [m for m in messages if m.question_id == question.id]
            answers = [m.content for m in related if m.role == "candidate"]
            follow_ups = [m.content for m in related if m.message_type == "follow_up"]
            evals = [e for e in evaluations if e.question_id == question.id]
            lines = [
                f"### 第 {question.sequence} 题 [{question.topic}/{question.dimension}/"
                f"{label(DIFFICULTY_LABELS, question.difficulty)}]",
                f"问题:{question.question}",
                f"考察目标:{question.objective or '未标注'}",
            ]
            if question.key_points:
                lines.append("评分参考要点:" + ";".join(question.key_points))
            if follow_ups:
                lines.append("追问:" + " | ".join(text[:300] for text in follow_ups))
            if answers:
                lines.append("候选人回答:" + " | ".join(text[:800] for text in answers))
            else:
                lines.append("候选人回答:(未作答)")
            if evals:
                last = evals[-1]
                lines.append(
                    "内部评估:分数 {score},准确 {accuracy}/5,完整 {completeness}/5,"
                    "深度 {depth}/5,逻辑 {logic}/5;遗漏:{gaps};错误:{errors}".format(
                        score=last.score,
                        accuracy=last.accuracy,
                        completeness=last.completeness,
                        depth=last.depth,
                        logic=last.logic,
                        gaps=";".join(last.weaknesses or []) or "无",
                        errors=";".join(
                            (last.raw_evaluation or {}).get("errors", []) or []
                        )
                        or "无",
                    )
                )
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks)

    def _messages(
        self,
        interview: Interview,
        questions: list[InterviewQuestion],
        messages: list[InterviewMessage],
        evaluations: list[InterviewEvaluation],
    ) -> list[dict[str, str]]:
        user = f"""面试信息:
{interview_brief(interview)}
模式:{label(MODE_LABELS, interview.interview_mode)}
风格:{label(STYLE_LABELS, interview.style)}

完整对话记录:
{format_transcript(messages, limit=120, per_message=900)}

逐题记录与内部评估:
{self._records(questions, messages, evaluations)}

请为所有实际出现过的题目(共 {len(questions)} 题)各生成一条 question_reviews。
只输出 JSON 对象。"""
        return [
            {"role": "system", "content": REPORTER_SYSTEM},
            {"role": "user", "content": user},
        ]

    async def generate(
        self,
        interview: Interview,
        questions: list[InterviewQuestion],
        messages: list[InterviewMessage],
        evaluations: list[InterviewEvaluation],
    ) -> ReportResult:
        result = await chat_json(
            self.client,
            self._messages(interview, questions, messages, evaluations),
            ReportResult,
            attempts=2,
            temperature=0.3,
            max_tokens=6000,
        )
        dimensions = result.dimensions.model_dump()
        scored = {
            key: _clamp(value) for key, value in dimensions.items()
        }
        reviews = {review.sequence: review for review in result.question_reviews}
        ordered_reviews = [
            reviews[q.sequence].model_dump()
            if q.sequence in reviews
            else {
                "sequence": q.sequence,
                "score": 0,
                "strengths": [],
                "gaps": ["模型未生成该题的复盘,请参考对话记录。"],
                "reference_answer": "",
                "knowledge_points": [],
                "suggestions": [],
            }
            for q in questions
        ]
        return result.model_copy(
            update={
                "overall_score": _clamp(result.overall_score),
                "dimensions": result.dimensions.model_copy(update=scored),
                "question_reviews": [
                    QuestionReview.model_validate(item) for item in ordered_reviews
                ],
            }
        )
