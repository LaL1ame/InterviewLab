"""Interview lifecycle API.

State machine (persisted in ``interviews.status``):
    CREATED → IN_PROGRESS → (PAUSED ⇄ IN_PROGRESS)* → COMPLETED
    report failure → FAILED (POST /report can recover → COMPLETED)

Question-level statuses: pending → active → answered | skipped.

The interviewer's follow-up text is streamed from the LLM over SSE.  Planned
questions are streamed from the stored plan so the delivered question cannot
drift from what was reviewed and stored.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Iterator
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status as http_status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import SessionLocal, get_db
from ..models import (
    Interview,
    InterviewEvaluation,
    InterviewMessage,
    InterviewQuestion,
    InterviewReport,
    Resume,
    utcnow,
)
from ..schemas import (
    AnswerIn,
    InterviewCreate,
    InterviewListOut,
    InterviewOut,
    InterviewSummary,
    MessageOut,
    QuestionOut,
    ReportItemOut,
    ReportOut,
)
from ..services.ai import AIService, get_ai_service
from ..services.llm_client import LLMError

router = APIRouter(prefix="/api/interviews", tags=["interviews"])

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",
    "Connection": "keep-alive",
}


# ------------------------------------------------------------------ helpers
def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def chunk_text(text: str, size: int = 24) -> Iterator[str]:
    for index in range(0, len(text), size):
        yield text[index : index + size]


def get_interview_or_404(db: Session, interview_id: int) -> Interview:
    interview = db.get(Interview, interview_id)
    if interview is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "INTERVIEW_NOT_FOUND", "message": "面试不存在或已被删除。"},
        )
    return interview


def _answered_count(interview: Interview) -> int:
    return sum(1 for question in interview.questions if question.status == "answered")


def _summary(interview: Interview) -> InterviewSummary:
    report = interview.report
    return InterviewSummary(
        id=interview.id,
        candidate_name=interview.candidate_name,
        job_title=interview.job_title,
        company=interview.company,
        interview_mode=interview.interview_mode,
        difficulty=interview.difficulty,
        style=interview.style,
        total_questions=interview.total_questions,
        status=interview.status,
        created_at=interview.created_at,
        started_at=interview.started_at,
        completed_at=interview.completed_at,
        overall_score=report.overall_score if report else None,
        answered_count=_answered_count(interview),
        has_report=report is not None,
    )


def _detail(interview: Interview) -> InterviewOut:
    data = _summary(interview).model_dump()
    data.update(
        {
            "jd": interview.jd,
            "scope": interview.scope or [],
            "custom_scope": interview.custom_scope,
            "duration_minutes": interview.duration_minutes,
            "follow_up_limit": interview.follow_up_limit,
            "max_follow_up_depth": interview.max_follow_up_depth,
            "plan_summary": interview.plan_summary,
            "current_question_id": interview.current_question_id,
            "is_processing": interview.is_processing,
            "fail_reason": interview.fail_reason,
            "resume_id": interview.resume_id,
            "resume_file_name": interview.resume.file_name if interview.resume else None,
            "questions": [QuestionOut.model_validate(q) for q in interview.questions],
            "messages": [MessageOut.model_validate(m) for m in interview.messages],
        }
    )
    return InterviewOut(**data)


def _progress(interview: Interview) -> dict:
    current = next(
        (q for q in interview.questions if q.id == interview.current_question_id), None
    )
    return {
        "answered": _answered_count(interview),
        "total": len(interview.questions),
        "current_sequence": current.sequence if current else None,
        "status": interview.status,
    }


def _question_event(question: InterviewQuestion, follow_up: bool) -> dict:
    return {
        "id": question.id,
        "sequence": question.sequence,
        "topic": question.topic,
        "dimension": question.dimension,
        "difficulty": question.difficulty,
        "objective": question.objective,
        "follow_up_count": question.follow_up_count,
        "is_follow_up": follow_up,
        "text": question.question,
    }


def _active_question(db: Session, interview: Interview) -> InterviewQuestion:
    if interview.current_question_id:
        question = db.get(InterviewQuestion, interview.current_question_id)
        if question is not None:
            return question
    question = db.execute(
        select(InterviewQuestion)
        .where(
            InterviewQuestion.interview_id == interview.id,
            InterviewQuestion.status.in_(["active", "pending"]),
        )
        .order_by(InterviewQuestion.sequence)
        .limit(1)
    ).scalar_one_or_none()
    if question is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "NO_ACTIVE_QUESTION", "message": "当前没有可以作答的问题。"},
        )
    return question


# ------------------------------------------------------------------ create
@router.post("", response_model=InterviewOut, status_code=http_status.HTTP_201_CREATED)
async def create_interview(
    payload: InterviewCreate,
    db: Session = Depends(get_db),
    ai: AIService = Depends(get_ai_service),
) -> InterviewOut:
    resume = None
    if payload.resume_id is not None:
        resume = db.get(Resume, payload.resume_id)
        if resume is None:
            raise HTTPException(
                status_code=404,
                detail={"code": "RESUME_NOT_FOUND", "message": "所选简历不存在,请重新上传。"},
            )

    interview = Interview(
        candidate_name=payload.candidate_name,
        job_title=payload.job_title,
        company=payload.company,
        interview_mode=payload.interview_mode,
        difficulty=payload.difficulty,
        style=payload.style,
        total_questions=payload.total_questions,
        status="CREATED",
        resume_id=payload.resume_id,
        jd=payload.jd,
        scope=payload.scope,
        custom_scope=payload.custom_scope,
        duration_minutes=payload.duration_minutes,
        follow_up_limit=payload.follow_up_limit,
        max_follow_up_depth=payload.max_follow_up_depth,
    )
    db.add(interview)
    db.commit()
    db.refresh(interview)

    try:
        plan = await ai.plan(interview)
    except LLMError as exc:
        db.delete(interview)
        db.commit()
        raise HTTPException(
            status_code=502,
            detail={"code": "PLAN_FAILED", "message": f"面试计划生成失败:{exc.message}"},
        ) from exc
    except Exception as exc:  # noqa: BLE001
        db.delete(interview)
        db.commit()
        raise HTTPException(
            status_code=502,
            detail={"code": "PLAN_FAILED", "message": f"面试计划生成失败:{exc}"},
        ) from exc

    for index, planned in enumerate(plan.questions, start=1):
        db.add(
            InterviewQuestion(
                interview_id=interview.id,
                sequence=index,
                question=planned.question,
                topic=planned.topic or "综合",
                dimension=planned.dimension,
                difficulty=planned.difficulty,
                source=planned.source,
                objective=planned.objective,
                key_points=planned.key_points,
                status="pending",
            )
        )
    interview.total_questions = len(plan.questions)
    interview.plan_summary = plan.strategy
    interview.plan_strategy = {
        "focus_areas": plan.focus_areas,
        "questions": [q.model_dump() for q in plan.questions],
    }
    db.commit()
    db.refresh(interview)
    return _detail(interview)


# -------------------------------------------------------------------- read
@router.get("", response_model=InterviewListOut)
def list_interviews(
    db: Session = Depends(get_db),
    job: str | None = Query(default=None, max_length=120),
    status: str | None = Query(default=None, max_length=20),
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> InterviewListOut:
    conditions = []
    if job:
        conditions.append(Interview.job_title.like(f"%{job.strip()}%"))
    if status:
        conditions.append(Interview.status == status.strip().upper())
    if date_from:
        conditions.append(Interview.created_at >= datetime.combine(date_from, datetime.min.time()))
    if date_to:
        conditions.append(Interview.created_at <= datetime.combine(date_to, datetime.max.time()))

    total = db.execute(
        select(func.count(Interview.id)).where(*conditions)
    ).scalar_one()
    interviews = (
        db.execute(
            select(Interview)
            .where(*conditions)
            .order_by(Interview.created_at.desc(), Interview.id.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    return InterviewListOut(
        items=[_summary(interview) for interview in interviews], total=total
    )


@router.get("/{interview_id}", response_model=InterviewOut)
def get_interview(interview_id: int, db: Session = Depends(get_db)) -> InterviewOut:
    interview = get_interview_or_404(db, interview_id)
    return _detail(interview)


@router.delete("/{interview_id}")
def delete_interview(interview_id: int, db: Session = Depends(get_db)) -> dict:
    interview = get_interview_or_404(db, interview_id)
    db.delete(interview)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------- start
@router.post("/{interview_id}/start")
def start_interview(
    interview_id: int, db: Session = Depends(get_db)
) -> StreamingResponse:
    interview = get_interview_or_404(db, interview_id)
    if interview.status in {"COMPLETED", "FAILED"}:
        raise HTTPException(
            status_code=409,
            detail={"code": "ALREADY_FINISHED", "message": "该面试已结束,不能重新开始。"},
        )
    if interview.status == "PAUSED":
        raise HTTPException(
            status_code=409,
            detail={"code": "IS_PAUSED", "message": "面试处于暂停状态,请先恢复面试。"},
        )

    started_now = False
    if interview.status == "CREATED":
        if not interview.questions:
            raise HTTPException(
                status_code=409,
                detail={"code": "NO_QUESTIONS", "message": "面试问题计划为空,请重新创建面试。"},
            )
        question = interview.questions[0]
        question.status = "active"
        interview.current_question_id = question.id
        interview.status = "IN_PROGRESS"
        interview.started_at = interview.started_at or utcnow()
        exists = any(
            m.question_id == question.id and m.message_type == "question"
            for m in interview.messages
        )
        if not exists:
            db.add(
                InterviewMessage(
                    interview_id=interview.id,
                    question_id=question.id,
                    role="interviewer",
                    content=question.question,
                    message_type="question",
                )
            )
        db.commit()
        started_now = True
    else:
        question = _active_question(db, interview)

    question_text = question.question
    question_payload = _question_event(question, follow_up=False)
    progress_payload = _progress(interview)

    def stream() -> Iterator[str]:
        yield sse("status", {"phase": "start", "text": "面试即将开始…"})
        if started_now:
            for chunk in chunk_text(question_text):
                yield sse("delta", {"text": chunk})
        yield sse("question", question_payload)
        yield sse("progress", progress_payload)
        yield sse("done", {"ok": True})

    return StreamingResponse(stream(), media_type="text/event-stream", headers=SSE_HEADERS)


# ------------------------------------------------------------------ answer
@router.post("/{interview_id}/answer")
def submit_answer(
    interview_id: int,
    payload: AnswerIn,
    db: Session = Depends(get_db),
    ai: AIService = Depends(get_ai_service),
) -> StreamingResponse:
    interview = get_interview_or_404(db, interview_id)
    if interview.status == "PAUSED":
        raise HTTPException(
            status_code=409,
            detail={"code": "IS_PAUSED", "message": "面试处于暂停状态,请先恢复面试。"},
        )
    if interview.status != "IN_PROGRESS":
        raise HTTPException(
            status_code=409,
            detail={
                "code": "NOT_IN_PROGRESS",
                "message": "当前面试不在进行中,无法提交回答。",
            },
        )
    if interview.is_processing:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "BUSY",
                "message": "上一条回答仍在处理中,请稍候。",
            },
        )

    question = _active_question(db, interview)
    answer_text = payload.text.strip()
    if not answer_text:
        raise HTTPException(
            status_code=422,
            detail={"code": "EMPTY_ANSWER", "message": "回答不能为空。"},
        )

    message = InterviewMessage(
        interview_id=interview.id,
        question_id=question.id,
        role="candidate",
        content=answer_text,
        message_type="answer",
    )
    db.add(message)
    interview.is_processing = True
    db.commit()
    db.refresh(message)

    return StreamingResponse(
        _answer_stream(interview_id, question.id, message.id, ai),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )


async def _answer_stream(
    interview_id: int,
    question_id: int,
    answer_message_id: int,
    ai: AIService,
) -> AsyncIterator[str]:
    db = SessionLocal()
    interview = None
    try:
        interview = db.get(Interview, interview_id)
        question = db.get(InterviewQuestion, question_id)
        if interview is None or question is None:
            yield sse("error", {"message": "面试数据已失效,请刷新页面。"})
            return
        history = list(
            db.execute(
                select(InterviewMessage)
                .where(InterviewMessage.interview_id == interview_id)
                .order_by(InterviewMessage.id)
            )
            .scalars()
            .all()
        )
        answer = next(
            (m.content for m in history if m.id == answer_message_id), ""
        )

        yield sse("status", {"phase": "analyzing", "text": "面试官正在分析你的回答…"})
        try:
            evaluation = await ai.evaluate(interview, question, history, answer)
        except LLMError as exc:
            yield sse("error", {"message": f"回答评估失败:{exc.message}"})
            return
        except Exception as exc:  # noqa: BLE001
            yield sse("error", {"message": f"回答评估失败:{exc}"})
            return

        db.add(
            InterviewEvaluation(
                interview_id=interview.id,
                question_id=question.id,
                answer_message_id=answer_message_id,
                score=evaluation.score,
                accuracy=evaluation.accuracy,
                completeness=evaluation.completeness,
                depth=evaluation.depth,
                logic=evaluation.logic,
                answered=evaluation.answered,
                strengths=evaluation.key_points_hit,
                weaknesses=evaluation.key_gaps + evaluation.errors,
                knowledge_points=[],
                suggestions=[],
                decision=evaluation.decision,
                follow_up_focus=evaluation.follow_up_focus,
                raw_evaluation=evaluation.model_dump(),
            )
        )
        db.flush()

        follow_allowed = (
            evaluation.decision == "follow_up"
            and evaluation.follow_up_worth
            and question.follow_up_count < interview.follow_up_limit
            and question.follow_up_count < interview.max_follow_up_depth
        )

        if follow_allowed:
            question.follow_up_count += 1
            yield sse(
                "status", {"phase": "follow_up", "text": "面试官准备追问…"}
            )
            parts: list[str] = []
            try:
                async for delta in ai.stream_follow_up(
                    interview,
                    question,
                    history,
                    evaluation.follow_up_focus,
                    evaluation.follow_up_reason,
                ):
                    parts.append(delta)
                    yield sse("delta", {"text": delta})
            except LLMError as exc:
                db.rollback()
                yield sse("error", {"message": f"追问生成失败:{exc.message}"})
                return
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                yield sse("error", {"message": f"追问生成失败:{exc}"})
                return

            text = "".join(parts).strip()
            if not text:
                db.rollback()
                yield sse("error", {"message": "模型没有生成有效的追问,请重新提交回答。"})
                return
            db.add(
                InterviewMessage(
                    interview_id=interview.id,
                    question_id=question.id,
                    role="interviewer",
                    content=text,
                    message_type="follow_up",
                )
            )
            db.commit()
            db.refresh(question)
            yield sse("question", _question_event(question, follow_up=True))
            yield sse("progress", _progress(interview))
            yield sse("done", {"ok": True})
            return

        # Move on to the next planned question.
        question.status = "answered"
        db.flush()
        next_question = db.execute(
            select(InterviewQuestion)
            .where(
                InterviewQuestion.interview_id == interview.id,
                InterviewQuestion.sequence > question.sequence,
                InterviewQuestion.status == "pending",
            )
            .order_by(InterviewQuestion.sequence)
            .limit(1)
        ).scalar_one_or_none()

        if next_question is not None:
            next_question.status = "active"
            interview.current_question_id = next_question.id
            db.add(
                InterviewMessage(
                    interview_id=interview.id,
                    question_id=next_question.id,
                    role="interviewer",
                    content="好的,我们进入下一个问题。",
                    message_type="transition",
                )
            )
            db.commit()

            yield sse("status", {"phase": "next_question", "text": "进入下一题…"})
            for chunk in chunk_text(next_question.question):
                yield sse("delta", {"text": chunk})
            db.add(
                InterviewMessage(
                    interview_id=interview.id,
                    question_id=next_question.id,
                    role="interviewer",
                    content=next_question.question,
                    message_type="question",
                )
            )
            db.commit()
            db.refresh(next_question)
            yield sse("question", _question_event(next_question, follow_up=False))
            yield sse("progress", _progress(interview))
            yield sse("done", {"ok": True})
            return

        interview.status = "COMPLETED"
        interview.current_question_id = None
        interview.completed_at = utcnow()
        db.commit()
        yield sse(
            "completed",
            {
                "message": "所有问题已作答完毕,可以生成面试报告。",
                "progress": _progress(interview),
            },
        )
        yield sse("done", {"ok": True})
    finally:
        try:
            interview = db.get(Interview, interview_id)
            if interview is not None and interview.is_processing:
                interview.is_processing = False
                db.commit()
        except Exception:  # noqa: BLE001 - never mask the original error
            db.rollback()
        finally:
            db.close()


# --------------------------------------------------------------- skip/next
@router.post("/{interview_id}/next")
def next_question(interview_id: int, db: Session = Depends(get_db)) -> dict:
    interview = get_interview_or_404(db, interview_id)
    if interview.status != "IN_PROGRESS":
        raise HTTPException(
            status_code=409,
            detail={"code": "NOT_IN_PROGRESS", "message": "面试不在进行中。"},
        )
    if interview.is_processing:
        raise HTTPException(
            status_code=409,
            detail={"code": "BUSY", "message": "正在处理上一条回答,请稍候。"},
        )
    question = _active_question(db, interview)
    question.status = "skipped"
    next_question_row = db.execute(
        select(InterviewQuestion)
        .where(
            InterviewQuestion.interview_id == interview.id,
            InterviewQuestion.sequence > question.sequence,
            InterviewQuestion.status == "pending",
        )
        .order_by(InterviewQuestion.sequence)
        .limit(1)
    ).scalar_one_or_none()

    if next_question_row is None:
        interview.status = "COMPLETED"
        interview.current_question_id = None
        interview.completed_at = utcnow()
        db.commit()
        return {"completed": True, "interview": _detail(interview).model_dump(mode="json")}

    next_question_row.status = "active"
    interview.current_question_id = next_question_row.id
    db.add(
        InterviewMessage(
            interview_id=interview.id,
            question_id=next_question_row.id,
            role="interviewer",
            content=next_question_row.question,
            message_type="question",
        )
    )
    db.commit()
    db.refresh(interview)
    return {
        "completed": False,
        "question": _question_event(next_question_row, follow_up=False),
        "interview": _detail(interview).model_dump(mode="json"),
    }


# ------------------------------------------------------------ pause/resume
@router.post("/{interview_id}/pause")
def pause_interview(interview_id: int, db: Session = Depends(get_db)) -> dict:
    interview = get_interview_or_404(db, interview_id)
    if interview.status == "PAUSED":
        return {"ok": True, "status": interview.status}
    if interview.status != "IN_PROGRESS":
        raise HTTPException(
            status_code=409,
            detail={"code": "NOT_IN_PROGRESS", "message": "只有进行中的面试可以暂停。"},
        )
    if interview.is_processing:
        raise HTTPException(
            status_code=409,
            detail={"code": "BUSY", "message": "面试官仍在处理上一条回答,请稍后再暂停。"},
        )
    interview.status = "PAUSED"
    interview.paused_at = utcnow()
    db.commit()
    return {"ok": True, "status": interview.status}


@router.post("/{interview_id}/resume")
def resume_interview(interview_id: int, db: Session = Depends(get_db)) -> dict:
    interview = get_interview_or_404(db, interview_id)
    if interview.status == "IN_PROGRESS":
        return {"ok": True, "status": interview.status}
    if interview.status != "PAUSED":
        raise HTTPException(
            status_code=409,
            detail={"code": "NOT_PAUSED", "message": "该面试当前不处于暂停状态。"},
        )
    interview.status = "IN_PROGRESS"
    interview.paused_at = None
    db.commit()
    return {"ok": True, "status": interview.status, "interview": _detail(interview).model_dump(mode="json")}


# ----------------------------------------------------------- finish/report
def _report_out(interview: Interview) -> ReportOut:
    report = interview.report
    if report is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "REPORT_NOT_FOUND", "message": "该面试还没有生成报告。"},
        )
    reviews = {
        int(item.get("sequence", 0)): item
        for item in (report.report_content or {}).get("question_reviews", [])
        if isinstance(item, dict)
    }
    items: list[ReportItemOut] = []
    for question in interview.questions:
        related = [m for m in interview.messages if m.question_id == question.id]
        answers = [m.content for m in related if m.role == "candidate"]
        follow_ups = [m.content for m in related if m.message_type == "follow_up"]
        evaluation = next(
            (
                e
                for e in reversed(interview.evaluations)
                if e.question_id == question.id
            ),
            None,
        )
        evaluation_data = None
        if evaluation is not None:
            evaluation_data = {
                "score": evaluation.score,
                "accuracy": evaluation.accuracy,
                "completeness": evaluation.completeness,
                "depth": evaluation.depth,
                "logic": evaluation.logic,
                "answered": evaluation.answered,
                "strengths": evaluation.strengths or [],
                "weaknesses": evaluation.weaknesses or [],
            }
        items.append(
            ReportItemOut(
                sequence=question.sequence,
                question=question.question,
                topic=question.topic,
                dimension=question.dimension,
                difficulty=question.difficulty,
                source=question.source,
                follow_up_count=question.follow_up_count,
                answers=answers,
                follow_ups=follow_ups,
                evaluation=evaluation_data,
                review=reviews.get(question.sequence),
            )
        )
    return ReportOut(
        id=report.id,
        interview_id=interview.id,
        overall_score=report.overall_score,
        summary=report.summary,
        strengths=report.strengths or [],
        weaknesses=report.weaknesses or [],
        dimensions=report.dimensions or {},
        improvement_plan=report.improvement_plan or {},
        created_at=report.created_at,
        interview={
            "id": interview.id,
            "candidate_name": interview.candidate_name,
            "job_title": interview.job_title,
            "company": interview.company,
            "interview_mode": interview.interview_mode,
            "difficulty": interview.difficulty,
            "style": interview.style,
            "total_questions": interview.total_questions,
            "scope": interview.scope or [],
            "created_at": interview.created_at.isoformat() if interview.created_at else None,
            "started_at": interview.started_at.isoformat() if interview.started_at else None,
            "completed_at": interview.completed_at.isoformat() if interview.completed_at else None,
        },
        items=items,
    )


async def _generate_report(
    db: Session, interview: Interview, ai: AIService
) -> InterviewReport:
    result = await ai.generate_report(
        interview, interview.questions, interview.messages, interview.evaluations
    )
    report = interview.report
    if report is None:
        report = InterviewReport(interview_id=interview.id)
        db.add(report)
    report.overall_score = result.overall_score
    report.summary = result.summary
    report.strengths = result.strengths
    report.weaknesses = result.weaknesses
    report.dimensions = result.dimensions.model_dump()
    report.improvement_plan = result.improvement_plan.model_dump()
    report.report_content = result.model_dump()
    interview.status = "COMPLETED"
    interview.completed_at = interview.completed_at or utcnow()
    interview.fail_reason = None
    db.commit()
    db.refresh(interview)
    return report


@router.post("/{interview_id}/finish", response_model=ReportOut)
async def finish_interview(
    interview_id: int,
    db: Session = Depends(get_db),
    ai: AIService = Depends(get_ai_service),
) -> ReportOut:
    interview = get_interview_or_404(db, interview_id)
    if interview.report is not None:
        return _report_out(interview)
    if interview.is_processing:
        raise HTTPException(
            status_code=409,
            detail={"code": "BUSY", "message": "面试官仍在处理上一条回答,请稍候再结束。"},
        )
    if interview.status == "CREATED":
        raise HTTPException(
            status_code=409,
            detail={"code": "NOT_STARTED", "message": "面试尚未开始,无法生成报告。"},
        )

    interview.status = "COMPLETED"
    interview.current_question_id = None
    interview.completed_at = interview.completed_at or utcnow()
    for question in interview.questions:
        if question.status == "active":
            question.status = "answered"
    db.commit()

    try:
        await _generate_report(db, interview, ai)
    except LLMError as exc:
        interview.status = "FAILED"
        interview.fail_reason = exc.message
        db.commit()
        raise HTTPException(
            status_code=502,
            detail={"code": "REPORT_FAILED", "message": f"报告生成失败:{exc.message}"},
        ) from exc
    except Exception as exc:  # noqa: BLE001
        interview.status = "FAILED"
        interview.fail_reason = str(exc)
        db.commit()
        raise HTTPException(
            status_code=502,
            detail={"code": "REPORT_FAILED", "message": f"报告生成失败:{exc}"},
        ) from exc
    return _report_out(interview)


@router.get("/{interview_id}/report", response_model=ReportOut)
def get_report(interview_id: int, db: Session = Depends(get_db)) -> ReportOut:
    interview = get_interview_or_404(db, interview_id)
    return _report_out(interview)


@router.post("/{interview_id}/report", response_model=ReportOut)
async def generate_report(
    interview_id: int,
    db: Session = Depends(get_db),
    ai: AIService = Depends(get_ai_service),
) -> ReportOut:
    interview = get_interview_or_404(db, interview_id)
    if interview.status in {"CREATED", "IN_PROGRESS", "PAUSED"} and interview.report is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "NOT_FINISHED", "message": "请先结束面试,再生成报告。"},
        )
    if interview.is_processing:
        raise HTTPException(
            status_code=409,
            detail={"code": "BUSY", "message": "面试官仍在处理,请稍候。"},
        )
    try:
        await _generate_report(db, interview, ai)
    except LLMError as exc:
        interview.status = "FAILED"
        interview.fail_reason = exc.message
        db.commit()
        raise HTTPException(
            status_code=502,
            detail={"code": "REPORT_FAILED", "message": f"报告生成失败:{exc.message}"},
        ) from exc
    return _report_out(interview)
