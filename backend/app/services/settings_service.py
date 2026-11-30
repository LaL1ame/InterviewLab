"""Local settings storage (SQLite) with secret masking."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Setting

DEFAULTS: dict[str, dict[str, Any]] = {
    "llm": {
        "base_url": "https://api.deepseek.com",
        "api_key": "",
        "model": "deepseek-chat",
        "temperature": 0.7,
    },
    "interview": {
        "difficulty": "mid",
        "style": "standard",
        "total_questions": 8,
        "auto_speak": True,
        "speech_rate": 1.0,
        "voice_mode": "text",
        "follow_up_limit": 2,
        "max_follow_up_depth": 2,
    },
}


@dataclass
class LLMConfig:
    base_url: str
    api_key: str
    model: str
    temperature: float


def _load_section(db: Session, key: str) -> dict[str, Any]:
    row = db.execute(select(Setting).where(Setting.key == key)).scalar_one_or_none()
    merged = dict(DEFAULTS.get(key, {}))
    if row:
        try:
            stored = json.loads(row.value)
        except (TypeError, ValueError):
            stored = {}
        if isinstance(stored, dict):
            merged.update(stored)
    return merged


def _save_section(db: Session, key: str, value: dict[str, Any]) -> None:
    row = db.execute(select(Setting).where(Setting.key == key)).scalar_one_or_none()
    encoded = json.dumps(value, ensure_ascii=False)
    if row:
        row.value = encoded
    else:
        db.add(Setting(key=key, value=encoded))
    db.commit()


def get_llm_section(db: Session) -> dict[str, Any]:
    return _load_section(db, "llm")


def get_interview_section(db: Session) -> dict[str, Any]:
    return _load_section(db, "interview")


def get_llm_config(db: Session) -> LLMConfig | None:
    section = get_llm_section(db)
    base_url = str(section.get("base_url") or "").strip()
    api_key = str(section.get("api_key") or "").strip()
    model = str(section.get("model") or "").strip()
    if not base_url or not model:
        return None
    try:
        temperature = float(section.get("temperature", 0.7))
    except (TypeError, ValueError):
        temperature = 0.7
    return LLMConfig(
        base_url=base_url,
        api_key=api_key,
        model=model,
        temperature=max(0.0, min(2.0, temperature)),
    )


LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}


def is_llm_ready(config: LLMConfig | None) -> bool:
    """A usable config needs base URL + model, and a key unless it targets a
    local OpenAI-compatible server (Ollama, LM Studio, vLLM, ...)."""
    if config is None or not config.base_url or not config.model:
        return False
    if config.api_key.strip():
        return True
    host = (urlparse(config.base_url).hostname or "").lower()
    return host in LOCAL_HOSTS


def mask_api_key(api_key: str) -> str:
    if not api_key:
        return ""
    if len(api_key) <= 8:
        return "••••••"
    return f"{api_key[:3]}••••••{api_key[-4:]}"


def update_settings(
    db: Session,
    *,
    llm: dict[str, Any] | None,
    interview: dict[str, Any] | None,
    clear_api_key: bool = False,
) -> None:
    if llm is not None or clear_api_key:
        section = _load_section(db, "llm")
        if llm is not None:
            for field in ("base_url", "model"):
                if llm.get(field) is not None and str(llm[field]).strip():
                    section[field] = str(llm[field]).strip()
            if llm.get("temperature") is not None:
                section["temperature"] = float(llm["temperature"])
            # An empty api_key means "keep the stored one"; use clear_api_key to remove.
            if llm.get("api_key"):
                section["api_key"] = str(llm["api_key"]).strip()
        if clear_api_key:
            section["api_key"] = ""
        _save_section(db, "llm", section)

    if interview is not None:
        section = _load_section(db, "interview")
        for field, value in interview.items():
            if value is not None:
                section[field] = value
        _save_section(db, "interview", section)
