import json
import time
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import Settings, get_settings


class AIProviderError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass
class AIResponse:
    provider: str
    model: str
    data: dict[str, Any]
    token_usage: dict[str, Any] | None = None


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
        return {"items": parsed}
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


class AIProviderClient:
    """Configurable LLM provider supporting Google Gemini, OpenAI, OpenAI-compatible, and deterministic fallback."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def resolve_provider(self) -> tuple[str, str]:
        pref = (self.settings.AI_PROVIDER or "gemini").strip().lower()
        if pref == "gemini" and self.settings.GEMINI_API_KEY:
            return "gemini", self.settings.GEMINI_MODEL
        if pref == "openai" and self.settings.OPENAI_API_KEY:
            return "openai", self.settings.OPENAI_MODEL
        if (
            pref == "openai_compatible"
            and self.settings.OPENAI_COMPATIBLE_API_KEY
            and self.settings.OPENAI_COMPATIBLE_BASE_URL
            and self.settings.OPENAI_COMPATIBLE_MODEL
        ):
            return "openai_compatible", self.settings.OPENAI_COMPATIBLE_MODEL
        if pref == "deterministic":
            return "deterministic", "reqsora-rule-engine-v1"

        # Auto-select configured key if primary provider key isn't present
        if self.settings.GEMINI_API_KEY:
            return "gemini", self.settings.GEMINI_MODEL
        if self.settings.OPENAI_API_KEY:
            return "openai", self.settings.OPENAI_MODEL
        return "deterministic", "reqsora-rule-engine-v1"

    def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        fallback_fn: Any | None = None,
    ) -> AIResponse:
        provider, model = self.resolve_provider()
        if provider == "deterministic":
            if fallback_fn is None:
                return AIResponse(provider=provider, model=model, data={})
            return AIResponse(provider=provider, model=model, data=fallback_fn())

        max_retries = max(0, self.settings.AI_MAX_RETRIES)
        last_exc: Exception | None = None
        for attempt in range(max_retries + 1):
            try:
                if provider == "gemini":
                    return self._call_gemini(system_prompt, user_prompt, model)
                if provider == "openai":
                    return self._call_openai_chat(
                        base_url=self.settings.OPENAI_API_BASE_URL,
                        api_key=self.settings.OPENAI_API_KEY or "",
                        model=model,
                        provider_name="openai",
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                    )
                return self._call_openai_chat(
                    base_url=self.settings.OPENAI_COMPATIBLE_BASE_URL or "",
                    api_key=self.settings.OPENAI_COMPATIBLE_API_KEY or "",
                    model=model,
                    provider_name="openai_compatible",
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                )
            except httpx.HTTPStatusError as exc:
                last_exc = exc
                if exc.response.status_code in {429, 500, 502, 503, 504} and attempt < max_retries:
                    time.sleep(min(2.0, 0.4 * (2**attempt)))
                    continue
                break
            except Exception as exc:
                last_exc = exc
                if attempt < max_retries:
                    time.sleep(0.3 * (attempt + 1))
                    continue
                break

        if fallback_fn is not None:
            data = fallback_fn()
            data["_fallback_reason"] = str(last_exc)
            return AIResponse(
                provider="deterministic_fallback",
                model="reqsora-rule-engine-v1",
                data=data,
            )
        raise AIProviderError(f"AI provider call failed: {last_exc}")

    def _call_gemini(self, system_prompt: str, user_prompt: str, model: str) -> AIResponse:
        api_key = (self.settings.GEMINI_API_KEY or "").strip()
        base = self.settings.GEMINI_API_BASE_URL.rstrip("/")
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt[:28000]}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "maxOutputTokens": self.settings.AI_MAX_OUTPUT_TOKENS,
                "temperature": 0.1,
            },
        }
        with httpx.Client(timeout=float(self.settings.AI_TIMEOUT_SECONDS)) as client:
            resp = client.post(
                f"{base}/models/{model}:generateContent",
                params={"key": api_key},
                json=payload,
            )
            resp.raise_for_status()
            body = resp.json()

        candidates = body.get("candidates") or []
        text = ""
        if candidates:
            parts = (candidates[0].get("content") or {}).get("parts") or []
            if parts:
                text = str(parts[0].get("text") or "{}")
        usage = body.get("usageMetadata")
        return AIResponse(
            provider="gemini",
            model=model,
            data=_extract_json_object(text),
            token_usage=usage,
        )

    def _call_openai_chat(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        provider_name: str,
        system_prompt: str,
        user_prompt: str,
    ) -> AIResponse:
        payload = {
            "model": model,
            "response_format": {"type": "json_object"},
            "temperature": 0.1,
            "max_tokens": self.settings.AI_MAX_OUTPUT_TOKENS,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt[:28000]},
            ],
        }
        with httpx.Client(timeout=float(self.settings.AI_TIMEOUT_SECONDS)) as client:
            resp = client.post(
                f"{base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {api_key.strip()}"},
                json=payload,
            )
            resp.raise_for_status()
            body = resp.json()

        content = str(body["choices"][0]["message"]["content"] or "{}")
        return AIResponse(
            provider=provider_name,
            model=model,
            data=_extract_json_object(content),
            token_usage=body.get("usage"),
        )
