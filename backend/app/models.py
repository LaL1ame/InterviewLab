"""SQLAlchemy ORM models.

The schema is intentionally normalised: interviews, questions, messages,
evaluations, reports, resumes and settings are separate tables so that every
piece of interview data is traceable and queryable.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    """Naive UTC timestamp (SQLite friendly)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Resume(Base):
    __tablename__ = "resumes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    file_name: Mapped[str] = mapped_column(String(255))
    file_path: Mapped[str] = mapped_column(String(500))
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    extracted_text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    interviews: Mapped[list["Interview"]] = relationship(back_populates="resume")


class Interview(Base):
    __tablename__ = "interviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    candidate_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    job_title: Mapped[str] = mapped_column(String(120))
    company: Mapped[str | None] = mapped_column(String(120), nullable=True)
    interview_mode: Mapped[str] = mapped_column(String(30), default="comprehensive")
    difficulty: Mapped[str] = mapped_column(String(20), default="mid")
    style: Mapped[str] = mapped_column(String(20), default="standard")
    total_questions: Mapped[int] = mapped_column(Integer, default=8)
    status: Mapped[str] = mapped_column(String(20), default="CREATED", index=True)
    resume_id: Mapped[int | None] = mapped_column(
        ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True
    )
    jd: Mapped[str | None] = mapped_column(Text, nullable=True)
    scope: Mapped[list[str]] = mapped_column(JSON, default=list)
    custom_scope: Mapped[str | None] = mapped_column(String(300), nullable=True)
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    follow_up_limit: Mapped[int] = mapped_column(Integer, default=2)
    max_follow_up_depth: Mapped[int] = mapped_column(Integer, default=2)

    plan_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    plan_strategy: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    current_question_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_processing: Mapped[bool] = mapped_column(Boolean, default=False)

    fail_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    paused_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow
    )

    resume: Mapped[Resume | None] = relationship(back_populates="interviews")
    questions: Mapped[list["InterviewQuestion"]] = relationship(
        back_populates="interview",
        cascade="all, delete-orphan",
        order_by="InterviewQuestion.sequence",
    )
    messages: Mapped[list["InterviewMessage"]] = relationship(
        back_populates="interview",
        cascade="all, delete-orphan",
        order_by="InterviewMessage.id",
    )
    evaluations: Mapped[list["InterviewEvaluation"]] = relationship(
        back_populates="interview",
        cascade="all, delete-orphan",
        order_by="InterviewEvaluation.id",
    )
    report: Mapped["InterviewReport | None"] = relationship(
        back_populates="interview", cascade="all, delete-orphan", uselist=False
    )


class InterviewQuestion(Base):
    __tablename__ = "interview_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    interview_id: Mapped[int] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), index=True
    )
    sequence: Mapped[int] = mapped_column(Integer)
    question: Mapped[str] = mapped_column(Text)
    topic: Mapped[str] = mapped_column(String(120), default="")
    dimension: Mapped[str] = mapped_column(String(60), default="")
    difficulty: Mapped[str] = mapped_column(String(20), default="mid")
    source: Mapped[str] = mapped_column(String(30), default="general")
    objective: Mapped[str] = mapped_column(Text, default="")
    key_points: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    follow_up_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    interview: Mapped[Interview] = relationship(back_populates="questions")
    messages: Mapped[list["InterviewMessage"]] = relationship(
        back_populates="question"
    )
    evaluations: Mapped[list["InterviewEvaluation"]] = relationship(
        back_populates="question"
    )


class InterviewMessage(Base):
    __tablename__ = "interview_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    interview_id: Mapped[int] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[int | None] = mapped_column(
        ForeignKey("interview_questions.id", ondelete="CASCADE"), nullable=True
    )
    role: Mapped[str] = mapped_column(String(20))  # interviewer | candidate | system
    content: Mapped[str] = mapped_column(Text)
    message_type: Mapped[str] = mapped_column(String(30), default="question")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)

    interview: Mapped[Interview] = relationship(back_populates="messages")
    question: Mapped[InterviewQuestion | None] = relationship(
        back_populates="messages"
    )


class InterviewEvaluation(Base):
    __tablename__ = "interview_evaluations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    interview_id: Mapped[int] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("interview_questions.id", ondelete="CASCADE"), index=True
    )
    answer_message_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score: Mapped[int] = mapped_column(Integer, default=0)
    accuracy: Mapped[int] = mapped_column(Integer, default=0)
    completeness: Mapped[int] = mapped_column(Integer, default=0)
    depth: Mapped[int] = mapped_column(Integer, default=0)
    logic: Mapped[int] = mapped_column(Integer, default=0)
    answered: Mapped[bool] = mapped_column(Boolean, default=True)
    strengths: Mapped[list[str]] = mapped_column(JSON, default=list)
    weaknesses: Mapped[list[str]] = mapped_column(JSON, default=list)
    knowledge_points: Mapped[list[str]] = mapped_column(JSON, default=list)
    suggestions: Mapped[list[str]] = mapped_column(JSON, default=list)
    reference_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    decision: Mapped[str] = mapped_column(String(20), default="next")
    follow_up_focus: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_evaluation: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    interview: Mapped[Interview] = relationship(back_populates="evaluations")
    question: Mapped[InterviewQuestion] = relationship(back_populates="evaluations")


class InterviewReport(Base):
    __tablename__ = "interview_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    interview_id: Mapped[int] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), unique=True, index=True
    )
    overall_score: Mapped[int] = mapped_column(Integer, default=0)
    summary: Mapped[str] = mapped_column(Text, default="")
    strengths: Mapped[list[str]] = mapped_column(JSON, default=list)
    weaknesses: Mapped[list[str]] = mapped_column(JSON, default=list)
    dimensions: Mapped[dict[str, int]] = mapped_column(JSON, default=dict)
    improvement_plan: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    report_content: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    interview: Mapped[Interview] = relationship(back_populates="report")


class Setting(Base):
    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    value: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow
    )
