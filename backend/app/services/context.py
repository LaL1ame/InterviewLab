"""Helpers that turn ORM objects into compact prompt context."""

from __future__ import annotations

from ..models import Interview, InterviewMessage

DIFFICULTY_LABELS = {"junior": "初级", "mid": "中级", "senior": "高级"}
STYLE_LABELS = {"friendly": "友好", "standard": "标准", "strict": "严格"}
MODE_LABELS = {
    "comprehensive": "综合面试",
    "specialized": "专项面试",
    "project": "项目拷打",
}
ROLE_LABELS = {"interviewer": "面试官", "candidate": "候选人", "system": "系统"}


def label(mapping: dict[str, str], key: str) -> str:
    return mapping.get(key, key)


def interview_brief(interview: Interview) -> str:
    parts = [
        f"目标岗位:{interview.job_title}",
        f"公司:{interview.company or '未指定'}",
        f"面试模式:{label(MODE_LABELS, interview.interview_mode)}",
        f"难度:{label(DIFFICULTY_LABELS, interview.difficulty)}",
        f"面试官风格:{label(STYLE_LABELS, interview.style)}",
        f"计划题量:{interview.total_questions} 题",
    ]
    if interview.duration_minutes:
        parts.append(f"计划时长:{interview.duration_minutes} 分钟")
    if interview.scope:
        parts.append("考察范围:" + "、".join(interview.scope))
    if interview.custom_scope:
        parts.append(f"自定义考察主题:{interview.custom_scope}")
    if interview.candidate_name:
        parts.append(f"候选人:{interview.candidate_name}")
    return "\n".join(parts)


def resume_excerpt(interview: Interview, limit: int = 6000) -> str:
    if interview.resume and interview.resume.extracted_text:
        text = interview.resume.extracted_text.strip()
        if len(text) > limit:
            text = text[:limit] + "\n……(简历过长,已截断)"
        return text
    return "(候选人未提供简历,请使用通用问题或围绕岗位要求提问)"


def jd_excerpt(interview: Interview, limit: int = 3500) -> str:
    jd = (interview.jd or "").strip()
    if not jd:
        return "(未提供岗位 JD)"
    if len(jd) > limit:
        jd = jd[:limit] + "\n……(JD 过长,已截断)"
    return jd


def format_transcript(
    messages: list[InterviewMessage],
    *,
    limit: int = 40,
    per_message: int = 800,
) -> str:
    if not messages:
        return "(暂无对话)"
    selected = messages[-limit:]
    lines: list[str] = []
    for message in selected:
        content = message.content.strip()
        if len(content) > per_message:
            content = content[:per_message] + "……"
        lines.append(f"[{ROLE_LABELS.get(message.role, message.role)}] {content}")
    return "\n".join(lines)


def format_question_context(question) -> str:
    parts = [
        f"当前问题(第 {question.sequence} 题):{question.question}",
        f"考察主题:{question.topic or '未标注'}",
        f"考察维度:{question.dimension or '未标注'}",
        f"难度:{label(DIFFICULTY_LABELS, question.difficulty)}",
        f"问题来源:{question.source or 'general'}",
        f"考察目标:{question.objective or '未标注'}",
    ]
    if question.key_points:
        parts.append("内部参考要点(不得直接透露给候选人):" + ";".join(question.key_points))
    if question.follow_up_count:
        parts.append(f"本题已追问次数:{question.follow_up_count}")
    return "\n".join(parts)
