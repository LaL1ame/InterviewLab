"""Pydantic request/response schemas and LLM structured-output models."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

InterviewMode = Literal["comprehensive", "specialized", "project"]
Difficulty = Literal["junior", "mid", "senior"]
Style = Literal["friendly", "standard", "strict"]

VALID_SCOPES = [
    "Python",
    "数据结构与算法",
    "操作系统",
    "计算机网络",
    "数据库",
    "Web 后端",
    "FastAPI",
    "AI 大模型应用",
    "RAG",
    "Agent",
    "LangChain",
    "LangGraph",
    "MCP",
    "项目经验",
    "简历深度挖掘",
    "系统设计",
]


# ---------------------------------------------------------------- interviews
class InterviewCreate(BaseModel):
    candidate_name: str | None = Field(default=None, max_length=80)
    job_title: str = Field(min_length=1, max_length=120)
    company: str | None = Field(default=None, max_length=120)
    interview_mode: InterviewMode = "comprehensive"
    difficulty: Difficulty = "mid"
    style: Style = "standard"
    total_questions: int = Field(default=8, ge=3, le=30)
    duration_minutes: int | None = Field(default=None, ge=5, le=180)
    resume_id: int | None = None
    jd: str | None = Field(default=None, max_length=20000)
    scope: list[str] = Field(default_factory=list)
    custom_scope: str | None = Field(default=None, max_length=300)
    follow_up_limit: int = Field(default=2, ge=0, le=3)
    max_follow_up_depth: int = Field(default=2, ge=1, le=3)

    @field_validator("job_title", "jd", "custom_scope")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("scope")
    @classmethod
    def _clean_scope(cls, value: list[str]) -> list[str]:
        seen: list[str] = []
        for item in value:
            item = str(item).strip()
            if item and item not in seen and len(seen) < 20:
                seen.append(item[:120])
        return seen


class AnswerIn(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sequence: int
    question: str
    topic: str
    dimension: str
    difficulty: str
    source: str
    objective: str
    status: str
    follow_up_count: int


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question_id: int | None
    role: str
    content: str
    message_type: str
    created_at: datetime


class ReportBrief(BaseModel):
    overall_score: int
    created_at: datetime


class InterviewSummary(BaseModel):
    id: int
    candidate_name: str | None
    job_title: str
    company: str | None
    interview_mode: str
    difficulty: str
    style: str
    total_questions: int
    status: str
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    overall_score: int | None = None
    answered_count: int = 0
    has_report: bool = False


class InterviewOut(InterviewSummary):
    jd: str | None
    scope: list[str]
    custom_scope: str | None
    duration_minutes: int | None
    follow_up_limit: int
    max_follow_up_depth: int
    plan_summary: str | None
    current_question_id: int | None
    is_processing: bool
    fail_reason: str | None
    resume_id: int | None
    resume_file_name: str | None = None
    questions: list[QuestionOut] = Field(default_factory=list)
    messages: list[MessageOut] = Field(default_factory=list)


class InterviewListOut(BaseModel):
    items: list[InterviewSummary]
    total: int


# ------------------------------------------------------------------ resumes
class ResumeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    file_name: str
    file_size: int
    char_count: int = 0
    created_at: datetime
    extracted_text: str = ""
    preview: str = ""


# ----------------------------------------------------------------- settings
class LLMSettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_url: str | None = Field(default=None, max_length=500)
    api_key: str | None = Field(default=None, max_length=500)
    model: str | None = Field(default=None, max_length=120)
    temperature: float | None = Field(default=None, ge=0, le=2)


class InterviewDefaultsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    difficulty: Difficulty | None = None
    style: Style | None = None
    total_questions: int | None = Field(default=None, ge=3, le=30)
    auto_speak: bool | None = None
    speech_rate: float | None = Field(default=None, ge=0.5, le=2.0)
    voice_mode: Literal["text", "voice"] | None = None
    follow_up_limit: int | None = Field(default=None, ge=0, le=3)
    max_follow_up_depth: int | None = Field(default=None, ge=1, le=3)


class SettingsIn(BaseModel):
    llm: LLMSettingsIn | None = None
    interview: InterviewDefaultsIn | None = None
    clear_api_key: bool = False


class LLMSettingsOut(BaseModel):
    base_url: str
    model: str
    temperature: float
    has_api_key: bool
    api_key_masked: str


class InterviewDefaultsOut(BaseModel):
    difficulty: str
    style: str
    total_questions: int
    auto_speak: bool
    speech_rate: float
    voice_mode: str
    follow_up_limit: int
    max_follow_up_depth: int


class SettingsOut(BaseModel):
    llm: LLMSettingsOut
    interview: InterviewDefaultsOut


class TestLLMIn(BaseModel):
    base_url: str | None = None
    api_key: str | None = None
    model: str | None = None


class TestLLMOut(BaseModel):
    ok: bool
    latency_ms: int
    model: str
    base_url: str
    message: str


# ------------------------------------------------------------------- report
class ReportItemOut(BaseModel):
    sequence: int
    question: str
    topic: str
    dimension: str
    difficulty: str
    source: str
    follow_up_count: int
    answers: list[str] = Field(default_factory=list)
    follow_ups: list[str] = Field(default_factory=list)
    evaluation: dict[str, Any] | None = None
    review: dict[str, Any] | None = None


class ReportOut(BaseModel):
    id: int
    interview_id: int
    overall_score: int
    summary: str
    strengths: list[str]
    weaknesses: list[str]
    dimensions: dict[str, int]
    improvement_plan: dict[str, Any]
    created_at: datetime
    interview: dict[str, Any]
    items: list[ReportItemOut]


# ----------------------------------------------------------------- dashboard
class DashboardStats(BaseModel):
    total_interviews: int
    completed_interviews: int
    reports_count: int
    average_score: float | None
    last_training_at: datetime | None
    total_questions_answered: int
    recent: list[InterviewSummary]
    dimension_averages: dict[str, float]


# ------------------------------------------------------- LLM output models
class PlannedQuestion(BaseModel):
    topic: str = ""
    dimension: str = "专业知识"
    difficulty: str = "mid"
    source: str = "general"
    objective: str = ""
    question: str = Field(min_length=4)
    key_points: list[str] = Field(default_factory=list)


class InterviewPlan(BaseModel):
    strategy: str = Field(min_length=4)
    focus_areas: list[str] = Field(default_factory=list)
    questions: list[PlannedQuestion] = Field(min_length=1)


class EvaluationResult(BaseModel):
    answered: bool = True
    score: int = Field(default=40, ge=0, le=100)
    accuracy: int = Field(default=3, ge=1, le=5)
    completeness: int = Field(default=3, ge=1, le=5)
    depth: int = Field(default=3, ge=1, le=5)
    logic: int = Field(default=3, ge=1, le=5)
    key_points_hit: list[str] = Field(default_factory=list)
    key_gaps: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    follow_up_worth: bool = False
    follow_up_reason: str = ""
    follow_up_focus: str = ""
    decision: Literal["follow_up", "next"] = "next"


class ReportDimensions(BaseModel):
    professional: int = Field(default=60, ge=0, le=100)
    depth: int = Field(default=60, ge=0, le=100)
    project: int = Field(default=60, ge=0, le=100)
    expression: int = Field(default=60, ge=0, le=100)
    analysis: int = Field(default=60, ge=0, le=100)
    engineering: int = Field(default=60, ge=0, le=100)


class QuestionReview(BaseModel):
    sequence: int
    score: int = Field(default=0, ge=0, le=100)
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    reference_answer: str = ""
    knowledge_points: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)


class ImprovementPlan(BaseModel):
    knowledge_points: list[str] = Field(default_factory=list)
    retry_questions: list[str] = Field(default_factory=list)
    project_weaknesses: list[str] = Field(default_factory=list)
    next_training: list[str] = Field(default_factory=list)
    weekly_plan: list[str] = Field(default_factory=list)


class ReportResult(BaseModel):
    overall_score: int = Field(default=0, ge=0, le=100)
    summary: str = ""
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    dimensions: ReportDimensions = Field(default_factory=ReportDimensions)
    improvement_plan: ImprovementPlan = Field(default_factory=ImprovementPlan)
    question_reviews: list[QuestionReview] = Field(default_factory=list)


class DataStats(BaseModel):
    data_dir: str
    database_size: int
    uploads_size: int
    interviews: int
    resumes: int
    messages: int
