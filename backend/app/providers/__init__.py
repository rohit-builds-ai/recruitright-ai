"""Provider factory."""

from __future__ import annotations

from app.config import Settings
from app.providers.base import Provider, ProviderError
from app.providers.demo import DemoProvider

__all__ = ["Provider", "ProviderError", "get_provider", "provider_status"]


def get_provider(settings: Settings) -> Provider:
    if settings.llm_provider == "anthropic":
        from app.providers.anthropic_provider import AnthropicProvider

        key = settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else None
        return AnthropicProvider(settings.anthropic_model, key, settings.llm_timeout_seconds)
    if settings.llm_provider in ("openrouter", "groq"):
        from app.providers.openai_compat import OpenAICompatProvider

        key_secret = settings.llm_api_key
        if key_secret is None:  # also enforced by Settings validation
            raise ProviderError(f"{settings.llm_provider.upper()}_API_KEY is not set.", retryable=False)
        return OpenAICompatProvider(
            settings.llm_provider,
            settings.llm_model,
            key_secret.get_secret_value(),
            settings.llm_timeout_seconds,
            json_mode=settings.llm_json_mode,
        )
    return DemoProvider()


def provider_status(settings: Settings) -> dict[str, object]:
    if settings.llm_provider == "anthropic":
        return {
            "provider": "anthropic",
            "model": settings.anthropic_model,
            "is_demo": False,
            "credentials": "api_key" if settings.anthropic_api_key else "sdk_default_resolution",
        }
    if settings.llm_provider in ("openrouter", "groq"):
        return {
            "provider": settings.llm_provider,
            "model": settings.llm_model,
            "is_demo": False,
            "credentials": "api_key",
        }
    return {"provider": "demo", "model": DemoProvider.name, "is_demo": True, "credentials": "none_required"}
