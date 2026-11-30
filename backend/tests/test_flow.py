"""End-to-end interview flow through the real HTTP stack with a fake LLM."""

from __future__ import annotations

from conftest import parse_sse


def start(client, interview_id: int) -> list[tuple[str, dict]]:
    response = client.post(f"/api/interviews/{interview_id}/start")
    assert response.status_code == 200, response.text
    assert "text/event-stream" in response.headers["content-type"]
    return parse_sse(response.text)


def answer(client, interview_id: int, text: str) -> list[tuple[str, dict]]:
    response = client.post(
        f"/api/interviews/{interview_id}/answer", json={"text": text}
    )
    assert response.status_code == 200, response.text
    return parse_sse(response.text)


def event(events, name):
    return [payload for event_name, payload in events if event_name == name]


def test_full_interview_flow(client, created_interview):
    interview_id = created_interview["id"]
    assert created_interview["status"] == "CREATED"
    assert len(created_interview["questions"]) == 3
    assert created_interview["questions"][0]["question"]

    events = start(client, interview_id)
    assert "question" in [name for name, _ in events]
    first_question = event(events, "question")[0]
    assert first_question["sequence"] == 1
    assert event(events, "delta")

    detail = client.get(f"/api/interviews/{interview_id}").json()
    assert detail["status"] == "IN_PROGRESS"
    messages_after_start = len(detail["messages"])
    assert messages_after_start == 1

    # Starting twice must not duplicate the opening question.
    start(client, interview_id)
    detail = client.get(f"/api/interviews/{interview_id}").json()
    assert len(detail["messages"]) == messages_after_start

    # 1) Answer with a follow-up request -> streamed follow-up.
    events = answer(client, interview_id, "我会用生成器实现流式处理,并做了背压控制。[追问]")
    follow_questions = event(events, "question")
    assert follow_questions and follow_questions[0]["is_follow_up"] is True
    streamed = "".join(item["text"] for item in event(events, "delta"))
    assert "实现细节" in streamed

    detail = client.get(f"/api/interviews/{interview_id}").json()
    assert detail["questions"][0]["follow_up_count"] == 1

    # 2) Plain answer -> next planned question.
    events = answer(client, interview_id, "我会先判断瓶颈,再做针对性优化。")
    next_questions = event(events, "question")
    assert next_questions[0]["sequence"] == 2
    assert next_questions[0]["is_follow_up"] is False

    # 3) Two more answers end the interview.
    events = answer(client, interview_id, "第二题的作答。")
    assert event(events, "question")[0]["sequence"] == 3
    events = answer(client, interview_id, "第三题的作答。")
    assert "completed" in [name for name, _ in events]

    detail = client.get(f"/api/interviews/{interview_id}").json()
    assert detail["status"] == "COMPLETED"
    assert detail["is_processing"] is False

    message_types = [message["message_type"] for message in detail["messages"]]
    assert message_types.count("question") == 3
    assert message_types.count("follow_up") == 1
    assert message_types.count("answer") == 4

    # Finish -> report generated from the real transcript.
    response = client.post(f"/api/interviews/{interview_id}/finish")
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["overall_score"] == 78
    assert len(report["items"]) == 3
    assert report["items"][0]["answers"]
    assert report["items"][0]["review"]["reference_answer"]
    assert report["dimensions"]["depth"] == 70

    fetched = client.get(f"/api/interviews/{interview_id}/report").json()
    assert fetched["id"] == report["id"]
    assert fetched["summary"]

    # Dashboard aggregates.
    dashboard = client.get("/api/dashboard").json()
    assert dashboard["total_interviews"] == 1
    assert dashboard["reports_count"] == 1
    assert dashboard["average_score"] == 78.0
    assert dashboard["dimension_averages"]["professional"] == 82.0
    assert dashboard["total_questions_answered"] == 4

    # History filters.
    assert client.get("/api/interviews", params={"job": "后端"}).json()["total"] == 1
    assert client.get("/api/interviews", params={"job": "前端"}).json()["total"] == 0


def test_follow_up_limit_moves_on(client, created_interview):
    interview_id = created_interview["id"]
    start(client, interview_id)
    for _ in range(2):
        events = answer(client, interview_id, "这里有一些细节,继续。[追问]")
        assert event(events, "question")[0]["is_follow_up"] is True
    events = answer(client, interview_id, "这里还有细节。[追问]")
    payload = event(events, "question")[0]
    assert payload["is_follow_up"] is False
    assert payload["sequence"] == 2
    detail = client.get(f"/api/interviews/{interview_id}").json()
    assert detail["questions"][0]["follow_up_count"] == 2


def test_pause_resume_and_guards(client, created_interview):
    interview_id = created_interview["id"]

    response = client.post(f"/api/interviews/{interview_id}/answer", json={"text": "x"})
    assert response.status_code == 409
    response = client.post(f"/api/interviews/{interview_id}/finish")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "NOT_STARTED"

    start(client, interview_id)
    assert client.post(f"/api/interviews/{interview_id}/pause").status_code == 200
    assert client.get(f"/api/interviews/{interview_id}").json()["status"] == "PAUSED"
    assert client.post(f"/api/interviews/{interview_id}/answer", json={"text": "x"}).status_code == 409

    resumed = client.post(f"/api/interviews/{interview_id}/resume")
    assert resumed.status_code == 200
    assert resumed.json()["status"] == "IN_PROGRESS"

    events = answer(client, interview_id, "继续作答。")
    assert event(events, "question")


def test_evaluation_failure_keeps_session_usable(client, created_interview):
    interview_id = created_interview["id"]
    start(client, interview_id)
    events = answer(client, interview_id, "这道题我会。[失败]")
    errors = event(events, "error")
    assert errors and "评估失败" in errors[0]["message"]

    detail = client.get(f"/api/interviews/{interview_id}").json()
    assert detail["is_processing"] is False
    assert detail["status"] == "IN_PROGRESS"

    events = answer(client, interview_id, "重新组织一下答案。")
    assert event(events, "question")


def test_report_failure_then_retry(client, created_interview):
    interview_id = created_interview["id"]
    start(client, interview_id)
    answer(client, interview_id, "第一题。")
    answer(client, interview_id, "第二题。")
    answer(client, interview_id, "第三题。")

    client.fake_ai.fail_report = True
    response = client.post(f"/api/interviews/{interview_id}/finish")
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "REPORT_FAILED"
    detail = client.get(f"/api/interviews/{interview_id}").json()
    assert detail["status"] == "FAILED"
    assert detail["fail_reason"]

    client.fake_ai.fail_report = False
    response = client.post(f"/api/interviews/{interview_id}/report")
    assert response.status_code == 200, response.text
    assert response.json()["overall_score"] == 78
    detail = client.get(f"/api/interviews/{interview_id}").json()
    assert detail["status"] == "COMPLETED"


def test_delete_interview(client, created_interview):
    interview_id = created_interview["id"]
    assert client.delete(f"/api/interviews/{interview_id}").status_code == 200
    assert client.get(f"/api/interviews/{interview_id}").status_code == 404
    assert client.get("/api/interviews").json()["total"] == 0


def test_validation_errors(client):
    response = client.post("/api/interviews", json={"total_questions": 5})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"

    response = client.post(
        "/api/interviews", json={"job_title": "X", "total_questions": 1}
    )
    assert response.status_code == 422


def test_paused_interview_appears_in_history(client, created_interview):
    interview_id = created_interview["id"]
    start(client, interview_id)
    assert client.post(f"/api/interviews/{interview_id}/pause").status_code == 200

    listing = client.get("/api/interviews").json()
    assert listing["total"] == 1
    assert listing["items"][0]["status"] == "PAUSED"

    dashboard = client.get("/api/dashboard").json()
    assert dashboard["total_interviews"] == 1
    assert dashboard["recent"][0]["status"] == "PAUSED"

    # Paused interviews are still resumable from the detail page.
    detail = client.get(f"/api/interviews/{interview_id}").json()
    assert detail["status"] == "PAUSED"
    assert detail["current_question_id"] is not None
