"""Dashboard aggregates computed from real database rows."""

from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Interview, InterviewMessage, InterviewReport
from ..schemas import DashboardStats, InterviewSummary
from .interviews import _summary

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardStats)
def dashboard(db: Session = Depends(get_db)) -> DashboardStats:
    total = db.execute(select(func.count(Interview.id))).scalar_one()
    completed = db.execute(
        select(func.count(Interview.id)).where(Interview.status == "COMPLETED")
    ).scalar_one()
    reports = (
        db.execute(select(InterviewReport).order_by(InterviewReport.created_at))
        .scalars()
        .all()
    )
    average_score = (
        round(sum(report.overall_score for report in reports) / len(reports), 1)
        if reports
        else None
    )

    totals: dict[str, int] = defaultdict(int)
    counts: dict[str, int] = defaultdict(int)
    for report in reports:
        for key, value in (report.dimensions or {}).items():
            try:
                totals[key] += int(value)
                counts[key] += 1
            except (TypeError, ValueError):
                continue
    dimension_averages = {
        key: round(totals[key] / counts[key], 1) for key in totals if counts[key]
    }

    last_training = db.execute(select(func.max(Interview.created_at))).scalar_one_or_none()
    answered_messages = db.execute(
        select(func.count(InterviewMessage.id)).where(
            InterviewMessage.role == "candidate"
        )
    ).scalar_one()

    recent_rows = (
        db.execute(
            select(Interview)
            .order_by(Interview.created_at.desc(), Interview.id.desc())
            .limit(5)
        )
        .scalars()
        .all()
    )

    return DashboardStats(
        total_interviews=total,
        completed_interviews=completed,
        reports_count=len(reports),
        average_score=average_score,
        last_training_at=last_training,
        total_questions_answered=answered_messages,
        recent=[_summary(row) for row in recent_rows],
        dimension_averages=dimension_averages,
    )
