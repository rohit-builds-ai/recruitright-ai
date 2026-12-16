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
    return DemoProvider()


def provider_status(settings: Settings) -> dict[str, object]:
    if settings.llm_provider == "anthropic":
        return {
            "provider": "anthropic",
            "model": settings.anthropic_model,
            "is_demo": False,
            "credentials": "api_key" if settings.anthropic_api_key else "sdk_default_resolution",
        }
    return {"provider": "demo", "model": DemoProvider.name, "is_demo": True, "credentials": "none_required"}
