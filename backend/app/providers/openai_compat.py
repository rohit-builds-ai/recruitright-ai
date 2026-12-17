"""Provider for OpenAI-compatible chat-completions APIs (OpenRouter, Groq).

- Output: JSON mode (`json_object`, widely supported) or `json_schema`, selected by LLM_JSON_MODE.
  Either way the reply is validated against the same Pydantic schema as every other provider;
  invalid output is retried once with the validation error, then raised as a ProviderError.
- Retries: bounded, exponential backoff with jitter, honouring `Retry-After` (capped).
- Grounding: quotes are verified against the resume by the caller, never trusted from the model.
- The API key is sent only in the Authorization header and never logged.
"""

from __future__ import annotations

import contextlib
import json
import random
import re
import time
from collections.abc import Callable
from typing import Any, Literal, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.prompts import tasks
from app.providers.base import ProviderError, Usage
from app.providers.structured import StructuredLLMProvider

T = TypeVar("T", bound=BaseModel)

BASE_URLS = {
    "openrouter": "https://openrouter.ai/api/v1",
    "groq": "https://api.groq.com/openai/v1",
}
JsonMode = Literal["json_object", "json_schema"]

_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)
_MAX_RETRY_AFTER = 60.0


def _extract_json(content: str) -> str:
    m = _FENCE.match(content)
    if m:
        return m.group(1)
    start, end = content.find("{"), content.rfind("}")
    return content[start : end + 1] if start != -1 and end > start else content


class OpenAICompatProvider(StructuredLLMProvider):
    def __init__(
        self,
        vendor: str,
        model: str,
        api_key: str,
        timeout: float,
        *,
        json_mode: JsonMode = "json_object",
        max_attempts: int = 5,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if vendor not in BASE_URLS:
            raise ValueError(f"Unknown vendor {vendor!r}")
        self.vendor = vendor
        self.model = model
        self.name = f"{vendor}:{model}"
        self.usage = Usage()
        self.json_mode = json_mode
        self.max_attempts = max_attempts
        self._sleep = sleep
        self._client = httpx.Client(
            base_url=BASE_URLS[vendor],
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            timeout=timeout,
            transport=transport,
        )

    # ------------------------------------------------------------------ HTTP
    def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        for attempt in range(1, self.max_attempts + 1):
            try:
                r = self._client.post("/chat/completions", json=body)
            except httpx.TimeoutException as exc:
                if attempt == self.max_attempts:
                    raise ProviderError("Model provider timed out.") from exc
                self._backoff(attempt, None)
                continue
            except httpx.HTTPError as exc:
                if attempt == self.max_attempts:
                    raise ProviderError("Could not reach the model provider.") from exc
                self._backoff(attempt, None)
                continue

            if r.status_code == 200:
                data: dict[str, Any] = r.json()
                if "error" in data:  # some gateways return 200 with an error body
                    raise ProviderError(f"Model provider error: {self._error_text(data)}"[:300])
                return data
            if r.status_code in (401, 403):
                raise ProviderError(
                    f"{self.vendor} authentication failed; check {self.vendor.upper()}_API_KEY.", retryable=False
                )
            if r.status_code in (400, 404, 413, 422):
                raise ProviderError(
                    f"Model request rejected ({r.status_code}): {self._error_text(r)}"[:300], retryable=False
                )
            if r.status_code == 429 or r.status_code >= 500:
                if attempt == self.max_attempts:
                    kind = "rate limit reached" if r.status_code == 429 else f"error ({r.status_code})"
                    raise ProviderError(f"Model provider {kind}.")
                self._backoff(attempt, r.headers.get("retry-after"))
                continue
            raise ProviderError(f"Model provider error ({r.status_code}).", retryable=False)
        raise ProviderError("Model provider unavailable.")  # pragma: no cover - loop always returns or raises

    def _backoff(self, attempt: int, retry_after: str | None) -> None:
        delay = min(2.0**attempt, 30.0) * (0.5 + random.random())  # noqa: S311  # nosec B311 - jitter, not crypto
        if retry_after:
            with contextlib.suppress(ValueError):  # HTTP-date form is ignored; backoff still applies
                delay = max(delay, min(float(retry_after), _MAX_RETRY_AFTER))
        self._sleep(delay)

    @staticmethod
    def _error_text(source: httpx.Response | dict[str, Any]) -> str:
        try:
            data = source.json() if isinstance(source, httpx.Response) else source
            err = data.get("error", data)
            return str(err.get("message", err) if isinstance(err, dict) else err)
        except (ValueError, AttributeError):
            return source.text[:200] if isinstance(source, httpx.Response) else ""

    # ------------------------------------------------------------------ structured call
    def _response_format(self, schema: type[BaseModel]) -> dict[str, Any]:
        if self.json_mode == "json_schema":
            return {
                "type": "json_schema",
                "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema(), "strict": False},
            }
        return {"type": "json_object"}

    def _parse(self, prompt: str, schema: type[T], max_tokens: int = 16000) -> T:
        system = (
            f"{tasks.SYSTEM_PROMPT}\n\nRespond with a single JSON object only, no prose and no code fences. "
            f"It must validate against this JSON Schema:\n{json.dumps(schema.model_json_schema())}"
        )
        messages: list[dict[str, str]] = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
        last_error = ""
        for _ in range(2):  # one repair attempt on invalid output
            data = self._post(
                {
                    "model": self.model,
                    "messages": messages,
                    "max_tokens": max_tokens,
                    "temperature": 0,
                    "response_format": self._response_format(schema),
                }
            )
            u = data.get("usage") or {}
            self.usage.add(
                Usage(input_tokens=u.get("prompt_tokens") or 0, output_tokens=u.get("completion_tokens") or 0, calls=1)
            )
            choice = (data.get("choices") or [{}])[0]
            finish = choice.get("finish_reason")
            content = (choice.get("message") or {}).get("content") or ""
            if finish == "length":
                raise ProviderError("Model output was truncated.")
            if finish == "content_filter":
                raise ProviderError("The model declined this request.", retryable=False)
            try:
                return schema.model_validate_json(_extract_json(content))
            except ValidationError as exc:
                last_error = str(exc)[:1500]
                messages = [
                    *messages[:2],
                    {"role": "assistant", "content": content[:8000]},
                    {
                        "role": "user",
                        "content": "That JSON did not validate against the schema. Errors:\n"
                        f"{last_error}\nReturn the corrected JSON object only.",
                    },
                ]
        raise ProviderError(f"Model returned output that did not match the schema: {last_error[:200]}")
