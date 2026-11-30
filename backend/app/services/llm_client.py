"""Minimal OpenAI-compatible LLM client (async, streaming capable).

Only this module knows about HTTP/JSON details of the provider.  Business
services (planner / interviewer / evaluator / reporter) depend solely on
``LLMClient`` so a provider change is a configuration change, not a rewrite.
"""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from .settings_service import LLMConfig

TModel = TypeVar("TModel", bound=BaseModel)

REQUEST_TIMEOUT = httpx.Timeout(connect=15.0, read=240.0, write=30.0, pool=15.0)


class LLMError(Exception):
    """Raised for any provider-side failure with a human readable message."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class LLMClient:
    def __init__(self, config: LLMConfig) -> None:
        self.config = config

    # ------------------------------------------------------------------ http
    @property
    def endpoint(self) -> str:
        base = self.config.base_url.strip().rstrip("/")
        if base.endswith("/chat/completions"):
            return base
        if base.endswith("/v1") or base.endswith("/v1beta"):
            return f"{base}/chat/completions"
        return f"{base}/v1/chat/completions"

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        return headers

    def _payload(
        self,
        messages: list[dict[str, str]],
        *,
        stream: bool,
        json_mode: bool,
        temperature: float | None,
        max_tokens: int | None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "temperature": self.config.temperature if temperature is None else temperature,
            "stream": stream,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        if max_tokens:
            payload["max_tokens"] = max_tokens
        return payload

    @staticmethod
    async def _error_from_response(response: httpx.Response) -> LLMError:
        detail = ""
        try:
            data = response.json()
            if isinstance(data, dict):
                err = data.get("error")
                if isinstance(err, dict):
                    detail = str(err.get("message") or err.get("code") or "")
                elif err:
                    detail = str(err)
                detail = detail or str(data.get("message") or "")
        except Exception:  # noqa: BLE001 - body may be plain text/HTML
            text = (await response.aread()).decode("utf-8", "ignore")
            detail = text[:300]
        detail = detail.strip() or response.reason_phrase
        return LLMError(
            f"LLM 服务返回错误 (HTTP {response.status_code}): {detail}",
            status_code=response.status_code,
        )

    # ------------------------------------------------------------------ calls
    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool = False,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        if not self.config.base_url or not self.config.model:
            raise LLMError("尚未配置 LLM 服务,请先在「设置」中填写 Base URL 与模型名称。")

        payload = self._payload(
            messages,
            stream=False,
            json_mode=json_mode,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.post(
                self.endpoint, headers=self._headers(), json=payload
            )
            if response.status_code == 400 and json_mode:
                # Some compatible providers do not support response_format.
                payload.pop("response_format", None)
                response = await client.post(
                    self.endpoint, headers=self._headers(), json=payload
                )
        if response.status_code != 200:
            raise await self._error_from_response(response)

        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMError("LLM 返回内容格式异常,无法解析 choices/message。") from exc
        return (content or "").strip()

    async def stream(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        if not self.config.base_url or not self.config.model:
            raise LLMError("尚未配置 LLM 服务,请先在「设置」中填写 Base URL 与模型名称。")

        payload = self._payload(
            messages,
            stream=True,
            json_mode=False,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            async with client.stream(
                "POST", self.endpoint, headers=self._headers(), json=payload
            ) as response:
                if response.status_code != 200:
                    raise await self._error_from_response(response)
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    chunk = line[5:].strip()
                    if not chunk or chunk == "[DONE]":
                        if chunk == "[DONE]":
                            return
                        continue
                    try:
                        data = json.loads(chunk)
                    except ValueError:
                        continue
                    choices = data.get("choices") or []
                    if not choices:
                        continue
                    delta = choices[0].get("delta") or {}
                    text = delta.get("content")
                    if text:
                        yield text

    async def test_connection(self) -> dict[str, Any]:
        started = time.perf_counter()
        content = await self.chat(
            [
                {"role": "system", "content": "你是一个连通性检测服务,只回复两个字。"},
                {"role": "user", "content": "请回复:正常"},
            ],
            temperature=0,
            max_tokens=16,
        )
        latency = int((time.perf_counter() - started) * 1000)
        return {
            "ok": True,
            "latency_ms": latency,
            "model": self.config.model,
            "base_url": self.config.base_url,
            "message": f"连接成功,模型返回: {content[:60]}",
        }


# --------------------------------------------------------------- JSON helper
def _extract_json_object(text: str) -> dict[str, Any] | None:
    text = (text or "").strip()
    if not text:
        return None
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except ValueError:
        pass
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char != "{":
            continue
        try:
            data, _ = decoder.raw_decode(text[index:])
        except ValueError:
            continue
        if isinstance(data, dict):
            return data
    return None


async def chat_json(
    client: LLMClient,
    messages: list[dict[str, str]],
    model_cls: type[TModel],
    *,
    attempts: int = 2,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> TModel:
    """Call the model, parse JSON, validate with Pydantic; retry with feedback."""

    conversation = list(messages)
    last_error = "模型没有返回可解析的 JSON。"
    for attempt in range(max(1, attempts)):
        content = await client.chat(
            conversation,
            json_mode=True,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        data = _extract_json_object(content)
        if data is not None:
            try:
                return model_cls.model_validate(data)
            except ValidationError as exc:
                last_error = f"JSON 结构不符合要求: {exc.errors()[:4]}"
        else:
            last_error = "输出中没有找到 JSON 对象。"
        if attempt + 1 < attempts:
            conversation = conversation + [
                {"role": "assistant", "content": content[:4000]},
                {
                    "role": "user",
                    "content": (
                        "上一次输出未通过校验,原因:"
                        f"{last_error}\n请严格按要求的 JSON 结构重新输出,"
                        "只输出一个 JSON 对象,不要包含 Markdown 代码块或解释文字。"
                    ),
                },
            ]
    raise LLMError(f"模型输出无法用于业务处理:{last_error}")
