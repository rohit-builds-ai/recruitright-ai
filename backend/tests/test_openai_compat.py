"""OpenAI-compatible provider (OpenRouter / Groq) against a mocked HTTP layer. No network calls."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import httpx
import pytest

from app.config import Settings
from app.domain import CriterionDraft
from app.providers import get_provider, provider_status
from app.providers.base import ProviderError
from app.providers.openai_compat import OpenAICompatProvider

AS_OF = date(2026, 12, 1)
RESUME = "Synthetic Person\nSKILLS\nPython, FastAPI, PostgreSQL\nEXPERIENCE\nBackend Engineer, Acme 2020-2025\n"
CRIT = CriterionDraft(text="Python", kind="must", category="skill", keywords=["python"])
ASSESSMENT = {"status": "supported", "confidence": "high", "explanation": "Listed.", "evidence": [{"quote": "Python"}]}


def _reply(content: str, finish: str = "stop") -> dict[str, Any]:
    return {
        "choices": [{"message": {"content": content}, "finish_reason": finish}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 20},
    }


def _provider(responses: list[httpx.Response], seen: list[dict[str, Any]] | None = None, **kw: Any):
    queue = list(responses)
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(
                {
                    "url": str(request.url),
                    "auth": request.headers.get("authorization"),
                    "body": json.loads(request.content),
                }
            )
        return queue.pop(0)

    p = OpenAICompatProvider(
        "groq", "test-model", "secret-key", 5.0, transport=httpx.MockTransport(handler), sleep=sleeps.append, **kw
    )
    return p, sleeps


def test_valid_json_is_parsed_and_usage_counted() -> None:
    seen: list[dict[str, Any]] = []
    p, _ = _provider([httpx.Response(200, json=_reply(json.dumps(ASSESSMENT)))], seen)
    a = p.assess_criterion(CRIT, RESUME, AS_OF)
    assert a.status == "supported" and a.evidence[0].quote == "Python"
    assert p.usage.calls == 1 and p.usage.input_tokens == 100
    assert seen[0]["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert seen[0]["auth"] == "Bearer secret-key"
    assert seen[0]["body"]["response_format"] == {"type": "json_object"}
    assert "JSON Schema" in seen[0]["body"]["messages"][0]["content"]


def test_code_fenced_json_is_accepted() -> None:
    p, _ = _provider([httpx.Response(200, json=_reply("```json\n" + json.dumps(ASSESSMENT) + "\n```"))])
    assert p.assess_criterion(CRIT, RESUME, AS_OF).status == "supported"


def test_invalid_output_is_repaired_once_then_fails() -> None:
    bad = httpx.Response(200, json=_reply('{"status": "maybe"}'))
    seen: list[dict[str, Any]] = []
    p, _ = _provider([bad, httpx.Response(200, json=_reply(json.dumps(ASSESSMENT)))], seen)
    assert p.assess_criterion(CRIT, RESUME, AS_OF).status == "supported"
    assert "did not validate" in seen[1]["body"]["messages"][-1]["content"]

    p2, _ = _provider([httpx.Response(200, json=_reply("not json")), httpx.Response(200, json=_reply("still not"))])
    with pytest.raises(ProviderError, match="did not match the schema"):
        p2.assess_criterion(CRIT, RESUME, AS_OF)


def test_rate_limit_retries_with_retry_after_then_succeeds() -> None:
    p, sleeps = _provider(
        [httpx.Response(429, headers={"retry-after": "7"}), httpx.Response(200, json=_reply(json.dumps(ASSESSMENT)))]
    )
    assert p.assess_criterion(CRIT, RESUME, AS_OF).status == "supported"
    assert len(sleeps) == 1 and sleeps[0] >= 7


def test_retries_are_bounded() -> None:
    p, sleeps = _provider([httpx.Response(503)] * 3, max_attempts=3)
    with pytest.raises(ProviderError) as exc:
        p.assess_criterion(CRIT, RESUME, AS_OF)
    assert exc.value.retryable and len(sleeps) == 2


def test_auth_failure_is_not_retried_and_hides_key() -> None:
    p, sleeps = _provider([httpx.Response(401, json={"error": {"message": "bad key"}})])
    with pytest.raises(ProviderError) as exc:
        p.assess_criterion(CRIT, RESUME, AS_OF)
    assert not exc.value.retryable and sleeps == []
    assert "secret-key" not in str(exc.value)


def test_truncated_output_raises() -> None:
    p, _ = _provider([httpx.Response(200, json=_reply('{"status":', finish="length"))])
    with pytest.raises(ProviderError, match="truncated"):
        p.assess_criterion(CRIT, RESUME, AS_OF)


def test_profile_quotes_not_in_resume_are_dropped() -> None:
    raw = {
        "display_name": "Synthetic Person",
        "email": "invented@example.com",
        "summary": None,
        "skills": [{"name": "Python", "quote": "Python"}, {"name": "Rust", "quote": "Rust expert"}],
        "experience": [],
        "education": [],
        "projects": [],
        "certifications": [],
        "total_years_experience": 5.0,
        "warnings": [],
    }
    p, _ = _provider([httpx.Response(200, json=_reply(json.dumps(raw)))])
    profile = p.extract_profile(RESUME, AS_OF)
    assert [s.name for s in profile.skills] == ["Python"]
    assert profile.email is None  # not present in the resume
    assert any("removed" in w for w in profile.warnings)


def test_json_schema_mode_sends_schema() -> None:
    seen: list[dict[str, Any]] = []
    p, _ = _provider([httpx.Response(200, json=_reply(json.dumps(ASSESSMENT)))], seen, json_mode="json_schema")
    p.assess_criterion(CRIT, RESUME, AS_OF)
    rf = seen[0]["body"]["response_format"]
    assert rf["type"] == "json_schema" and "properties" in rf["json_schema"]["schema"]


@pytest.mark.parametrize("vendor", ["openrouter", "groq"])
def test_settings_require_key_and_factory_builds_provider(vendor: str) -> None:
    with pytest.raises(ValueError, match=f"{vendor.upper()}_API_KEY"):
        Settings(_env_file=None, llm_provider=vendor)  # type: ignore[call-arg]
    s = Settings(_env_file=None, llm_provider=vendor, **{f"{vendor}_api_key": "sk-unique-test"})  # type: ignore[call-arg]
    prov = get_provider(s)
    assert isinstance(prov, OpenAICompatProvider) and prov.name.startswith(f"{vendor}:")
    status = provider_status(s)
    assert status["provider"] == vendor and status["is_demo"] is False and "sk-unique-test" not in json.dumps(status)
