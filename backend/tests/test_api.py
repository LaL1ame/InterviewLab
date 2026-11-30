"""Settings, health, resume parsing and data-management API tests."""

from __future__ import annotations

import fitz

from conftest import TEST_DATA_DIR


def test_health_reports_llm_not_configured(plain_client):
    data = plain_client.get("/api/health").json()
    assert data["status"] == "ok"
    assert data["db"] == "ok"
    assert data["llm_configured"] is False


def test_create_interview_blocked_without_llm(plain_client):
    response = plain_client.post(
        "/api/interviews", json={"job_title": "Python Engineer", "total_questions": 5}
    )
    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "LLM_NOT_CONFIGURED"


def test_settings_masking_and_update(client):
    response = client.put(
        "/api/settings",
        json={
            "llm": {
                "base_url": "https://api.example.com/v1",
                "api_key": "sk-test-secret-123456",
                "model": "test-model",
                "temperature": 0.3,
            },
            "interview": {"default": None},
        },
    )
    # "default" is not a field of InterviewDefaultsIn -> rejected by validation
    assert response.status_code == 422

    response = client.put(
        "/api/settings",
        json={
            "llm": {
                "base_url": "https://api.example.com/v1",
                "api_key": "sk-test-secret-123456",
                "model": "test-model",
                "temperature": 0.3,
            },
            "interview": {"difficulty": "senior", "total_questions": 12},
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["llm"]["has_api_key"] is True
    assert data["llm"]["api_key_masked"]
    assert "sk-test-secret-123456" not in response.text
    assert data["interview"]["difficulty"] == "senior"
    assert data["interview"]["total_questions"] == 12

    # Empty api_key on update must not wipe the stored key.
    again = client.put(
        "/api/settings", json={"llm": {"api_key": "", "model": "test-model-2"}}
    ).json()
    assert again["llm"]["has_api_key"] is True
    assert again["llm"]["model"] == "test-model-2"

    cleared = client.put("/api/settings", json={"clear_api_key": True}).json()
    assert cleared["llm"]["has_api_key"] is False
    assert cleared["llm"]["api_key_masked"] == ""

    settings_text = client.get("/api/settings").text
    assert "sk-test-secret-123456" not in settings_text


def test_resume_txt_roundtrip(client):
    content = ("张三,Python 后端工程师,负责订单系统与高并发接口设计。\n" * 5).encode("utf-8")
    response = client.post(
        "/api/resumes/upload", files={"file": ("my resume.txt", content, "text/plain")}
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["file_name"] == "my resume.txt"
    assert data["char_count"] > 20
    assert "张三" in data["extracted_text"]

    listing = client.get("/api/resumes").json()
    assert len(listing) == 1
    assert listing[0]["extracted_text"] == ""
    assert "张三" in listing[0]["preview"]

    detail = client.get(f"/api/resumes/{data['id']}").json()
    assert "张三" in detail["extracted_text"]

    uploads_before = len(list(TEST_DATA_DIR.joinpath("uploads").glob("*")))
    assert client.delete(f"/api/resumes/{data['id']}").status_code == 200
    assert client.get(f"/api/resumes/{data['id']}").status_code == 404
    assert len(list(TEST_DATA_DIR.joinpath("uploads").glob("*"))) == uploads_before - 1


def test_resume_pdf_extraction(client):
    document = fitz.open()
    page = document.new_page()
    text = "Zhang San, Python backend engineer, five years of experience with FastAPI."
    for line in range(12):
        page.insert_text((72, 72 + line * 14), text)
    pdf_bytes = document.tobytes()
    document.close()

    response = client.post(
        "/api/resumes/upload", files={"file": ("resume.pdf", pdf_bytes, "application/pdf")}
    )
    assert response.status_code == 201, response.text
    assert "Python backend engineer" in response.json()["extracted_text"]


def test_scanned_pdf_rejected_with_clear_message(client):
    document = fitz.open()
    document.new_page()  # no text layer
    pdf_bytes = document.tobytes()
    document.close()

    response = client.post(
        "/api/resumes/upload", files={"file": ("scan.pdf", pdf_bytes, "application/pdf")}
    )
    assert response.status_code == 422
    message = response.json()["error"]["message"]
    assert "OCR" in message


def test_resume_rejects_bad_extension_and_empty(client):
    response = client.post(
        "/api/resumes/upload", files={"file": ("virus.exe", b"MZ....", "application/octet-stream")}
    )
    assert response.status_code == 415

    response = client.post(
        "/api/resumes/upload", files={"file": ("empty.txt", b"", "text/plain")}
    )
    assert response.status_code == 422


def test_data_stats_and_clear(client, created_interview):
    stats = client.get("/api/data/stats").json()
    assert stats["interviews"] == 1
    assert stats["data_dir"] == str(TEST_DATA_DIR)

    cleared = client.delete("/api/data/interviews").json()
    assert cleared["deleted"] == 1
    assert client.get("/api/interviews").json()["total"] == 0


def test_clear_resumes_removes_files(client):
    content = ("李四,AI 工程师,负责 RAG 检索链路优化与流式接口设计。\n" * 5).encode("utf-8")
    response = client.post(
        "/api/resumes/upload", files={"file": ("resume.md", content, "text/markdown")}
    )
    assert response.status_code == 201
    assert len(list(TEST_DATA_DIR.joinpath("uploads").glob("*"))) >= 1

    result = client.delete("/api/data/resumes").json()
    assert result["deleted"] == 1
    assert result["files_removed"] == 1
    assert client.get("/api/resumes").json() == []
    assert list(TEST_DATA_DIR.joinpath("uploads").glob("*")) == []


def test_missing_report_returns_clear_404(client, created_interview):
    response = client.get(f"/api/interviews/{created_interview['id']}/report")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "REPORT_NOT_FOUND"
