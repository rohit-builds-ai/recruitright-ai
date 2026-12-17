"""Human-approval gate and security tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.logging_setup import redact

from .conftest import make_pdf, resume_text, upload


@pytest.fixture
def draft(client: TestClient, role: dict) -> dict:
    cid = upload(client, role["id"], "a.pdf", make_pdf(resume_text("backend_01_ava.txt")))["candidate_id"]
    client.post(f"/api/candidates/{cid}/runs")
    return client.get(f"/api/candidates/{cid}").json()["drafts"][0]


def test_send_without_approval_is_blocked(client: TestClient, draft: dict) -> None:
    r = client.post(f"/api/drafts/{draft['id']}/send")
    assert r.status_code == 409 and r.json()["error"]["code"] == "approval_required"
    assert client.get(f"/api/drafts/{draft['id']}").json()["status"] == "draft"


def test_approval_bound_to_reviewed_content(client: TestClient, draft: dict) -> None:
    r = client.post(f"/api/drafts/{draft['id']}/approve", json={"expected_hash": "0" * 64})
    assert r.status_code == 409 and r.json()["error"]["code"] == "stale_content"


def test_editing_after_approval_revokes_it(client: TestClient, draft: dict) -> None:
    client.post(f"/api/drafts/{draft['id']}/approve", json={"expected_hash": draft["content_hash"]})
    edited = client.patch(f"/api/drafts/{draft['id']}", json={"subject": "Changed", "body": "New body"}).json()
    assert edited["status"] == "draft" and edited["approved_by"] is None
    assert client.post(f"/api/drafts/{draft['id']}/send").status_code == 409


def test_duplicate_send_is_idempotent(client: TestClient, draft: dict) -> None:
    client.post(f"/api/drafts/{draft['id']}/approve", json={"expected_hash": draft["content_hash"]})
    first = client.post(f"/api/drafts/{draft['id']}/send").json()
    second = client.post(f"/api/drafts/{draft['id']}/send").json()
    assert first["send_receipt"] == second["send_receipt"]
    sends = [a for a in client.get("/api/activity").json() if a["action"] == "email.sent_mock"]
    assert len(sends) == 1


def test_sent_draft_cannot_be_edited_or_discarded(client: TestClient, draft: dict) -> None:
    client.post(f"/api/drafts/{draft['id']}/approve", json={"expected_hash": draft["content_hash"]})
    client.post(f"/api/drafts/{draft['id']}/send")
    assert client.patch(f"/api/drafts/{draft['id']}", json={"subject": "x", "body": "y"}).status_code == 409
    assert client.post(f"/api/drafts/{draft['id']}/discard").status_code == 409


def test_rerun_does_not_overwrite_approved_draft(client: TestClient, draft: dict) -> None:
    client.post(f"/api/drafts/{draft['id']}/approve", json={"expected_hash": draft["content_hash"]})
    cid = draft["candidate_id"]
    client.post(f"/api/candidates/{cid}/runs")
    drafts = client.get(f"/api/candidates/{cid}").json()["drafts"]
    assert len(drafts) == 1 and drafts[0]["status"] == "approved"
    assert drafts[0]["content_hash"] == draft["content_hash"]


def test_revoke_and_discard(client: TestClient, draft: dict) -> None:
    client.post(f"/api/drafts/{draft['id']}/approve", json={"expected_hash": draft["content_hash"]})
    assert client.post(f"/api/drafts/{draft['id']}/revoke").json()["status"] == "draft"
    assert client.post(f"/api/drafts/{draft['id']}/discard").json()["status"] == "discarded"
    assert (
        client.post(f"/api/drafts/{draft['id']}/approve", json={"expected_hash": draft["content_hash"]}).status_code
        == 409
    )


def test_changing_recipient_revokes_approval(client: TestClient, draft: dict) -> None:
    client.post(f"/api/drafts/{draft['id']}/approve", json={"expected_hash": draft["content_hash"]})
    client.patch(f"/api/candidates/{draft['candidate_id']}", json={"email": "other@example.com"})
    d = client.get(f"/api/drafts/{draft['id']}").json()
    assert d["status"] == "draft" and d["to_address"] == "other@example.com"


# ----------------------------------------------------------------- auth


def test_token_required_outside_demo(client: TestClient, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    settings = get_settings()
    monkeypatch.setattr(settings, "app_env", "development")
    from pydantic import SecretStr

    monkeypatch.setattr(settings, "api_token", SecretStr("s3cret-token"))
    assert client.get("/api/roles").status_code == 401
    assert client.get("/api/roles", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.get("/api/roles", headers={"Authorization": "Bearer s3cret-token"}).status_code == 200
    assert client.get("/api/health").status_code == 200  # health stays public


@pytest.mark.parametrize("env", ["production", "development"])
def test_non_demo_env_requires_token(env: str) -> None:
    """Outside demo/test mode the API needs a token; fail at startup with a clear message, not 401s later."""
    from app.config import Settings

    with pytest.raises(ValueError, match="API_TOKEN"):
        Settings(app_env=env, api_token=None)


def test_demo_seed_blocked_in_production(client: TestClient, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from pydantic import SecretStr

    settings = get_settings()
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "api_token", SecretStr("t"))
    r = client.post("/api/demo/seed", headers={"Authorization": "Bearer t"})
    assert r.status_code == 403


def test_rate_limit_on_runs(client: TestClient, role: dict, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(get_settings(), "run_rate_limit_per_minute", 2)
    cid = upload(client, role["id"], "a.pdf", make_pdf(resume_text("backend_01_ava.txt")))["candidate_id"]
    codes = [client.post(f"/api/candidates/{cid}/runs").status_code for _ in range(3)]
    assert codes[-1] == 429


def test_security_headers(client: TestClient) -> None:
    h = client.get("/api/health").headers
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"


def test_errors_do_not_leak_internals(client: TestClient) -> None:
    r = client.get("/api/runs/../../etc/passwd")
    assert "Traceback" not in r.text


def test_log_redaction() -> None:
    s = redact("contact jane@example.com or +1 (555) 010-9999 key sk-ant-abc123 id 808313ba493147928afe")
    assert "jane@" not in s and "555" not in s and "sk-ant-abc" not in s
    assert "808313ba493147928afe" in s


def test_audit_never_stores_contact_or_text(client: TestClient, draft: dict) -> None:
    acts = str(client.get("/api/activity").json())
    assert "@example.com" not in acts and "FastAPI" not in acts


def test_blank_env_values_mean_unset(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Copying .env.example leaves keys blank; blank must behave like unset, not like an empty token or URL."""
    from app.config import Settings

    for key in ("DATABASE_URL", "API_TOKEN", "ANTHROPIC_API_KEY"):
        monkeypatch.setenv(key, "")
    monkeypatch.setenv("APP_ENV", "demo")
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.database_url.startswith("sqlite:///")
    assert s.api_token is None and s.anthropic_api_key is None
    assert s.auth_required is False
