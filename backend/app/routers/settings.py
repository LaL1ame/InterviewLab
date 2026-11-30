"""Settings API.  API keys are write-only: responses only expose a mask."""

from __future__ import annotations

import httpx
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas import (
    InterviewDefaultsOut,
    LLMSettingsOut,
    SettingsIn,
    SettingsOut,
    TestLLMIn,
    TestLLMOut,
)
from ..services.llm_client import LLMClient, LLMError
from ..services.settings_service import (
    LLMConfig,
    get_interview_section,
    get_llm_config,
    get_llm_section,
    mask_api_key,
    update_settings,
)

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _read(db: Session) -> SettingsOut:
    llm = get_llm_section(db)
    defaults = get_interview_section(db)
    api_key = str(llm.get("api_key") or "")
    return SettingsOut(
        llm=LLMSettingsOut(
            base_url=str(llm.get("base_url") or ""),
            model=str(llm.get("model") or ""),
            temperature=float(llm.get("temperature") or 0.7),
            has_api_key=bool(api_key),
            api_key_masked=mask_api_key(api_key),
        ),
        interview=InterviewDefaultsOut.model_validate(defaults),
    )


@router.get("", response_model=SettingsOut)
def read_settings(db: Session = Depends(get_db)) -> SettingsOut:
    return _read(db)


@router.put("", response_model=SettingsOut)
def save_settings(payload: SettingsIn, db: Session = Depends(get_db)) -> SettingsOut:
    llm_data = payload.llm.model_dump(exclude_none=True) if payload.llm else None
    interview_data = (
        payload.interview.model_dump(exclude_none=True) if payload.interview else None
    )
    update_settings(
        db,
        llm=llm_data,
        interview=interview_data,
        clear_api_key=payload.clear_api_key,
    )
    return _read(db)


@router.post("/test-llm", response_model=TestLLMOut)
async def test_llm(payload: TestLLMIn, db: Session = Depends(get_db)) -> TestLLMOut:
    stored = get_llm_config(db)
    base_url = (payload.base_url or (stored.base_url if stored else "")).strip()
    model = (payload.model or (stored.model if stored else "")).strip()
    api_key = payload.api_key.strip() if payload.api_key else (
        stored.api_key if stored else ""
    )
    temperature = stored.temperature if stored else 0.7

    if not base_url or not model:
        return TestLLMOut(
            ok=False,
            latency_ms=0,
            model=model,
            base_url=base_url,
            message="请先填写 API Base URL 与模型名称。",
        )

    client = LLMClient(
        LLMConfig(
            base_url=base_url,
            api_key=api_key,
            model=model,
            temperature=temperature,
        )
    )
    try:
        result = await client.test_connection()
    except LLMError as exc:
        return TestLLMOut(
            ok=False,
            latency_ms=0,
            model=model,
            base_url=base_url,
            message=exc.message,
        )
    except httpx.HTTPError as exc:
        return TestLLMOut(
            ok=False,
            latency_ms=0,
            model=model,
            base_url=base_url,
            message=f"网络请求失败: {exc}",
        )
    return TestLLMOut(**result)
