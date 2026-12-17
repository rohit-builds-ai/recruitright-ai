"""Claude provider using typed structured outputs (Pydantic) via the Anthropic SDK.

- Structured outputs: `client.beta.messages.parse(output_format=Model)`; responses are
  validated against the Pydantic schema by the SDK.
- Refusal fallback: server-side `fallbacks="default"` is enabled; a final
  `stop_reason == "refusal"` raises a non-retryable ProviderError.
- Quotes returned by the model are verified against the resume by the caller
  (app.services.grounding); the provider is not trusted for grounding.
"""

from __future__ import annotations

from typing import TypeVar

import anthropic
from pydantic import BaseModel

from app.prompts import tasks
from app.providers.base import ProviderError, Usage
from app.providers.structured import StructuredLLMProvider

T = TypeVar("T", bound=BaseModel)
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AnthropicProvider(StructuredLLMProvider):
    def __init__(self, model: str, api_key: str | None, timeout: float) -> None:
        self.model = model
        self.name = f"anthropic:{model}"
        self.usage = Usage()
        self._client = (
            anthropic.Anthropic(api_key=api_key, timeout=timeout, max_retries=1)
            if api_key
            else anthropic.Anthropic(timeout=timeout, max_retries=1)
        )

    # ------------------------------------------------------------------ core call
    def _parse(self, prompt: str, schema: type[T], max_tokens: int = 16000) -> T:
        try:
            response = self._client.beta.messages.parse(
                model=self.model,
                max_tokens=max_tokens,
                system=tasks.SYSTEM_PROMPT,
                messages=[{"role": "user", "content": prompt}],
                output_format=schema,
                betas=[FALLBACK_BETA],
                fallbacks="default",
            )
        except anthropic.AuthenticationError as exc:
            raise ProviderError("Anthropic authentication failed; check ANTHROPIC_API_KEY.", retryable=False) from exc
        except anthropic.PermissionDeniedError as exc:
            raise ProviderError("Anthropic credentials lack permission for this model.", retryable=False) from exc
        except anthropic.BadRequestError as exc:
            raise ProviderError(f"Model request rejected: {exc.message}"[:300], retryable=False) from exc
        except anthropic.RateLimitError as exc:
            raise ProviderError("Model provider rate limit reached.") from exc
        except anthropic.APITimeoutError as exc:
            raise ProviderError("Model provider timed out.") from exc
        except anthropic.APIStatusError as exc:
            raise ProviderError(f"Model provider error ({exc.status_code}).") from exc
        except anthropic.APIConnectionError as exc:
            raise ProviderError("Could not reach the model provider.") from exc
        except anthropic.AnthropicError as exc:  # e.g. missing credentials
            raise ProviderError(f"Model provider unavailable: {type(exc).__name__}", retryable=False) from exc

        u = response.usage
        self.usage.add(Usage(input_tokens=u.input_tokens or 0, output_tokens=u.output_tokens or 0, calls=1))
        if response.stop_reason == "refusal":
            raise ProviderError("The model declined this request.", retryable=False)
        if response.stop_reason == "max_tokens":
            raise ProviderError("Model output was truncated.")
        parsed = response.parsed_output
        if parsed is None:
            raise ProviderError("Model returned output that did not match the schema.")
        return parsed
