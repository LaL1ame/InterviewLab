"""A local OpenAI-compatible mock used for development and browser E2E tests.

It implements just enough of /v1/chat/completions for InterviewLab's four AI
roles (planner, interviewer, evaluator, reporter).  No network, no API key.

Run:  ../.venv/Scripts/python.exe mock_llm.py   (from scripts/)
Then in InterviewLab settings set Base URL = http://127.0.0.1:8010/v1,
model = mock-model, and leave the API key empty.
"""

from __future__ import annotations

import asyncio
import json
import re

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

app = FastAPI(title="InterviewLab Mock LLM")

TOPICS = [
    ("Python 并发与 GIL", "专业知识"),
    ("FastAPI 请求处理链路", "工程实践"),
    ("数据库索引与慢查询优化", "技术深度"),
    ("项目中的缓存与一致性设计", "项目理解"),
    ("接口性能评估与压测", "问题分析"),
    ("流式接口的异常处理", "工程实践"),
    ("依赖注入与可测试性", "技术深度"),
    ("线上故障定位过程", "问题分析"),
    ("任务队列与幂等设计", "项目理解"),
    ("代码评审中的取舍", "逻辑表达"),
]


def _planner(user_text: str) -> str:
    match = re.search(r"生成恰好\s*(\d+)\s*道", user_text)
    count = int(match.group(1)) if match else 5
    questions = []
    for index in range(count):
        topic, dimension = TOPICS[index % len(TOPICS)]
        questions.append(
            {
                "topic": topic,
                "dimension": dimension,
                "difficulty": "mid",
                "source": "general",
                "objective": f"验证候选人对「{topic}」的真实理解与工程经验",
                "question": (
                    f"假设你在真实项目中负责{topic}相关的模块,"
                    "请说明你会如何设计,以及如何权衡性能与可靠性?"
                ),
                "key_points": ["核心概念", "设计取舍", "验证方式"],
            }
        )
    return json.dumps(
        {
            "strategy": "Mock 面试官将围绕并发、Web 后端与项目实践逐层提问。",
            "focus_areas": ["Python", "Web 后端", "项目经验"],
            "questions": questions,
        },
        ensure_ascii=False,
    )


def _evaluator(user_text: str) -> str:
    follow_match = re.search(r"本题已追问次数:(\d+)", user_text)
    follow_count = int(follow_match.group(1)) if follow_match else 0
    answer = user_text.split("候选人本轮回答:")[-1].strip()
    refused = "不会" in answer or len(answer) < 8
    follow = follow_count == 0 and not refused
    return json.dumps(
        {
            "answered": not refused,
            "score": 20 if refused else 76,
            "accuracy": 2 if refused else 4,
            "completeness": 2 if refused else 3,
            "depth": 2 if refused else 3,
            "logic": 3 if refused else 4,
            "key_points_hit": [] if refused else ["说明了设计思路"],
            "key_gaps": [] if refused else ["缺少量化验证数据"],
            "errors": [],
            "follow_up_worth": follow,
            "follow_up_reason": "回答停留在设计层面" if follow else "",
            "follow_up_focus": "具体的实现细节与线上验证方式" if follow else "",
            "decision": "follow_up" if follow else "next",
        },
        ensure_ascii=False,
    )


def _interviewer() -> str:
    return "你能结合刚才的回答,具体说明一下这个方案在线上是如何验证效果与稳定性的吗?"


def _reporter(user_text: str) -> str:
    total_match = re.search(r"共\s*(\d+)\s*题", user_text)
    count = int(total_match.group(1)) if total_match else 5
    reviews = []
    for sequence in range(1, count + 1):
        reviews.append(
            {
                "sequence": sequence,
                "score": 78,
                "strengths": ["能说明设计思路"],
                "gaps": ["缺少量化数据与失败场景分析"],
                "reference_answer": (
                    "先明确目标与约束,再给出核心方案;说明为什么选择该方案、"
                    "关键实现细节、失败时的降级策略,并用监控或压测数据验证效果。"
                ),
                "knowledge_points": ["并发模型", "可观测性", "容量评估"],
                "suggestions": ["补充一个真实压测案例", "说明异常路径的处理"],
            }
        )
    return json.dumps(
        {
            "overall_score": 82,
            "summary": "候选人基础扎实,能够说明常见方案的设计思路,但在量化验证、异常场景与工程取舍上仍不够深入。建议下一轮重点练习项目细节与性能数据。",
            "strengths": ["表达清晰", "方案完整", "能解释设计原因"],
            "weaknesses": ["缺少量化验证", "异常场景考虑不足", "部分细节停留在概念层"],
            "dimensions": {
                "professional": 84,
                "depth": 72,
                "project": 78,
                "expression": 86,
                "analysis": 76,
                "engineering": 70,
            },
            "improvement_plan": {
                "knowledge_points": ["Python GIL 与并发模型", "数据库索引与执行计划"],
                "retry_questions": ["线上性能问题如何定位"],
                "project_weaknesses": ["缺少压测与监控数据"],
                "next_training": ["项目深度拷打", "系统设计"],
                "weekly_plan": ["Day1 复习 GIL 并写并发示例", "Day2 对一个接口做压测并记录数据"],
            },
            "question_reviews": reviews,
        },
        ensure_ascii=False,
    )


def _respond(messages: list[dict]) -> str:
    system = messages[0].get("content", "") if messages else ""
    user = "\n".join(message.get("content", "") for message in messages)
    if "连通性检测" in system:
        return "正常"
    if "面试设计" in system:
        return _planner(user)
    if "评估引擎" in system:
        return _evaluator(user)
    if "复盘专家" in system:
        return _reporter(user)
    if "提出**一个**追问" in system:
        return _interviewer()
    return "好的。"


async def _stream(text: str):
    for index in range(0, len(text), 8):
        chunk = {
            "id": "mock",
            "object": "chat.completion.chunk",
            "choices": [{"index": 0, "delta": {"content": text[index : index + 8]}}],
        }
        yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
        await asyncio.sleep(0.005)
    yield "data: [DONE]\n\n"


@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    body = await request.json()
    messages = body.get("messages") or []
    content = _respond(messages)
    if body.get("stream"):
        return StreamingResponse(_stream(content), media_type="text/event-stream")
    return JSONResponse(
        {
            "id": "mock",
            "object": "chat.completion",
            "model": body.get("model", "mock-model"),
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                }
            ],
        }
    )


@app.get("/v1/models")
def models():
    return {"data": [{"id": "mock-model", "object": "model"}]}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8010, log_level="warning")
