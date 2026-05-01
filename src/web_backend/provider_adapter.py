"""LLM provider adapters for the hosted PillTime backend."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from typing import Protocol, Any
from urllib import request, error


class ProviderError(RuntimeError):
    """Raised when the configured provider cannot complete a request."""


@dataclass(frozen=True)
class ProviderResult:
    text: str
    provider_name: str
    model_name: str
    raw_response: dict[str, Any] | None = None


class ChatProvider(Protocol):
    provider_name: str
    model_name: str

    def generate_answer(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        grounded_answer: str,
    ) -> ProviderResult:
        ...


class EvidenceOnlyProvider:
    provider_name = "evidence_only"
    model_name = "local-grounded-template"

    def generate_answer(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        grounded_answer: str,
    ) -> ProviderResult:
        return ProviderResult(
            text=grounded_answer.strip() or "I do not have enough grounded evidence to answer.",
            provider_name=self.provider_name,
            model_name=self.model_name,
            raw_response=None,
        )


@dataclass(frozen=True)
class GeminiConfig:
    api_key: str
    model: str
    base_url: str = "https://generativelanguage.googleapis.com/v1beta/models"
    timeout_s: float = 30.0


@dataclass(frozen=True)
class OpenAIConfig:
    api_key: str
    model: str
    provider_name: str = "openai"
    base_url: str = "https://api.openai.com/v1/chat/completions"
    timeout_s: float = 30.0


def _post_json(
    *,
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    timeout_s: float,
    provider_label: str,
) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = request.Request(
        url,
        data=body,
        method="POST",
        headers={
            **headers,
            "Content-Type": "application/json",
        },
    )
    try:
        with request.urlopen(req, timeout=timeout_s) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise ProviderError(f"{provider_label} HTTP error {exc.code}: {detail}") from exc
    except error.URLError as exc:
        raise ProviderError(f"{provider_label} connection error: {exc.reason}") from exc


def _normalize_openai_base_url(base_url: str) -> str:
    value = str(base_url or "").strip()
    if not value:
        return "https://api.openai.com/v1/chat/completions"
    if value.rstrip("/").endswith("/chat/completions"):
        return value.rstrip("/")
    return value.rstrip("/") + "/chat/completions"


class GeminiChatProvider:
    provider_name = "gemini"

    def __init__(self, config: GeminiConfig) -> None:
        self.config = config
        self.model_name = config.model

    def _endpoint_url(self) -> str:
        return f"{self.config.base_url.rstrip('/')}/{self.config.model}:generateContent"

    def _extract_text(self, data: dict[str, Any]) -> str:
        candidates = data.get("candidates") or []
        if not candidates:
            prompt_feedback = data.get("promptFeedback") or {}
            block_reason = prompt_feedback.get("blockReason")
            if block_reason:
                raise ProviderError(f"Gemini blocked request: {block_reason}")
            raise ProviderError("Gemini response missing candidates")
        content = candidates[0].get("content") or {}
        parts = content.get("parts") or []
        text_parts: list[str] = []
        for item in parts:
            if isinstance(item, dict):
                text = str(item.get("text") or "").strip()
                if text:
                    text_parts.append(text)
        if text_parts:
            return "\n".join(text_parts)
        raise ProviderError("Gemini response missing text content")

    def generate_answer(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        grounded_answer: str,
    ) -> ProviderResult:
        payload = {
            "system_instruction": {
                "parts": [
                    {"text": system_prompt},
                ]
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {
                            "text": user_prompt + "\n\nGrounded draft answer:\n" + grounded_answer,
                        }
                    ],
                }
            ],
            "generationConfig": {
                "temperature": 0.2,
            },
        }
        raw = _post_json(
            url=self._endpoint_url(),
            payload=payload,
            headers={"x-goog-api-key": self.config.api_key},
            timeout_s=self.config.timeout_s,
            provider_label="Gemini",
        )
        return ProviderResult(
            text=self._extract_text(raw),
            provider_name=self.provider_name,
            model_name=self.config.model,
            raw_response=raw,
        )


class OpenAIChatProvider:
    provider_name = "openai"

    def __init__(self, config: OpenAIConfig) -> None:
        self.config = config
        self.provider_name = config.provider_name
        self.model_name = config.model

    def _extract_text(self, data: dict[str, Any]) -> str:
        choices = data.get("choices") or []
        if not choices:
            raise ProviderError("OpenAI response missing choices")
        message = choices[0].get("message") or {}
        content = message.get("content")
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    parts.append(str(item.get("text") or ""))
            text = "\n".join(part.strip() for part in parts if part.strip())
            if text:
                return text
        raise ProviderError("OpenAI response missing text content")

    def generate_answer(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        grounded_answer: str,
    ) -> ProviderResult:
        payload = {
            "model": self.config.model,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": user_prompt + "\n\nGrounded draft answer:\n" + grounded_answer,
                },
            ],
        }
        raw = _post_json(
            url=_normalize_openai_base_url(self.config.base_url),
            payload=payload,
            headers={"Authorization": f"Bearer {self.config.api_key}"},
            timeout_s=self.config.timeout_s,
            provider_label=self.provider_name,
        )
        return ProviderResult(
            text=self._extract_text(raw),
            provider_name=self.provider_name,
            model_name=self.config.model,
            raw_response=raw,
        )


def build_provider_from_env() -> ChatProvider:
    gemini_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    openai_key = (os.getenv("OPENAI_API_KEY") or "").strip()
    modelscope_key = (os.getenv("MODELSCOPE_ACCESS_TOKEN") or "").strip()
    provider = (os.getenv("PILLTIME_LLM_PROVIDER") or "").strip().lower()

    if not provider:
        if modelscope_key:
            provider = "modelscope"
        elif gemini_key:
            provider = "gemini"
        elif openai_key:
            provider = "openai"
        else:
            provider = "evidence_only"

    if provider == "gemini":
        model = (os.getenv("GEMINI_MODEL") or "gemini-2.5-flash").strip()
        base_url = (os.getenv("GEMINI_BASE_URL") or "https://generativelanguage.googleapis.com/v1beta/models").strip()
        timeout_s = float((os.getenv("GEMINI_TIMEOUT_S") or "30").strip())
        if not gemini_key:
            raise ProviderError("GEMINI_API_KEY is required when PILLTIME_LLM_PROVIDER=gemini")
        return GeminiChatProvider(
            GeminiConfig(api_key=gemini_key, model=model, base_url=base_url, timeout_s=timeout_s)
        )

    if provider == "openai":
        model = (os.getenv("OPENAI_MODEL") or "gpt-4.1-mini").strip()
        base_url = (os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1/chat/completions").strip()
        timeout_s = float((os.getenv("OPENAI_TIMEOUT_S") or "30").strip())
        if not openai_key:
            raise ProviderError("OPENAI_API_KEY is required when PILLTIME_LLM_PROVIDER=openai")
        return OpenAIChatProvider(
            OpenAIConfig(
                api_key=openai_key,
                model=model,
                provider_name="openai",
                base_url=base_url,
                timeout_s=timeout_s,
            )
        )

    if provider == "modelscope":
        model = (os.getenv("MODELSCOPE_MODEL") or "Qwen/Qwen3.5-35B-A3B").strip()
        base_url = (os.getenv("MODELSCOPE_BASE_URL") or "https://api-inference.modelscope.cn/v1/").strip()
        timeout_s = float((os.getenv("MODELSCOPE_TIMEOUT_S") or "30").strip())
        if not modelscope_key:
            raise ProviderError("MODELSCOPE_ACCESS_TOKEN is required when PILLTIME_LLM_PROVIDER=modelscope")
        return OpenAIChatProvider(
            OpenAIConfig(
                api_key=modelscope_key,
                model=model,
                provider_name="modelscope",
                base_url=base_url,
                timeout_s=timeout_s,
            )
        )

    if provider == "evidence_only":
        return EvidenceOnlyProvider()

    raise ProviderError(f"Unsupported provider: {provider}")
