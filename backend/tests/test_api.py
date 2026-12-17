"""API, contract and end-to-end journey tests (demo provider, no network)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from .conftest import BACKEND_JD, make_docx, make_pdf, resume_text, upload


def _analyze(client: TestClient, cand_id: str) -> dict:
    r = client.post(f"/api/candidates/{cand_id}/runs")
    assert r.status_code == 202, r.text
    run = client.get(f"/api/runs/{r.json()['id']}").json()  # background task ran inside TestClient
    assert run["status"] == "completed", run
    return run


def test_health_ready_version(client: TestClient) -> None:
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/ready").json() == {"status": "ready"}
    assert "prompt_version" in client.get("/api/version").json()


def test_system_status_reports_demo_provider(client: TestClient) -> None:
    s = client.get("/api/system/status").json()
    assert s["provider"]["is_demo"] is True
    assert "mock" in s["email_provider"]


def test_end_to_end_recruiter_journey(client: TestClient, role: dict) -> None:
    # 1. role created with extracted criteria
    assert role["must_count"] == 4 and role["nice_count"] == 1
    # 2. recruiter edits a criterion -> becomes recruiter-owned
    crit = role["criteria"][2]
    r = client.patch(f"/api/criteria/{crit['id']}", json={"keywords": ["Docker"], "text": "Docker in production"})
    assert r.status_code == 200 and r.json()["source"] == "recruiter"
    # 3. upload a PDF and a DOCX
    a = upload(client, role["id"], "ava.pdf", make_pdf(resume_text("backend_01_ava.txt")))
    b = upload(
        client,
        role["id"],
        "ben.docx",
        make_docx(resume_text("backend_02_ben.txt")),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert a["ok"] and b["ok"]
    # 4. analyse
    run = _analyze(client, a["candidate_id"])
    assert [e["tool"] for e in run["events"] if e["tool"]][0] == "parse_resume"
    # 5. evidence: every quote is present in the resume text and every criterion has a result
    detail = client.get(f"/api/candidates/{a['candidate_id']}").json()
    text = client.get(f"/api/candidates/{a['candidate_id']}/resume-text").json()["text"]
    assert len(detail["evidence"]) == 5
    for ev in detail["evidence"]:
        for span in ev["evidence"]:
            assert text[span["start"] : span["end"]] == span["quote"]
    assert detail["coverage"]["must_supported"] >= 3
    assert detail["display_name"] == "Ava Moreno"
    assert detail["stage"] == "new"  # QA-001 / FR-14: analysis never changes the stage; only a recruiter does
    # 6. interview questions exist, are linked to criteria, and are editable
    qs = detail["questions"]
    assert any(q["criterion_id"] for q in qs) and any(q["kind"] == "behavioral" for q in qs)
    r = client.patch(f"/api/questions/{qs[0]['id']}", json={"text": "Edited by recruiter: tell me more."})
    assert r.json()["source"] == "edited"
    assert client.delete(f"/api/questions/{qs[1]['id']}").status_code == 204
    # 7. draft -> approve -> send (mock)
    draft = detail["drafts"][0]
    assert draft["status"] == "draft"
    r = client.post(f"/api/drafts/{draft['id']}/approve", json={"expected_hash": draft["content_hash"]})
    assert r.status_code == 200 and r.json()["status"] == "approved"
    sent = client.post(f"/api/drafts/{draft['id']}/send").json()
    assert sent["status"] == "sent" and sent["send_receipt"].startswith("mock-")
    # 8. activity log records the approval and send without personal data
    acts = client.get("/api/activity").json()
    actions = [x["action"] for x in acts]
    assert "draft.approved" in actions and "email.sent_mock" in actions
    assert "ava.moreno@example.com" not in str(acts)
    # 9. dashboard
    dash = client.get("/api/dashboard").json()
    assert dash["candidates"] == 2 and dash["open_roles"] == 1


def test_candidate_list_filter_and_no_ranking(client: TestClient, role: dict) -> None:
    ids = [
        upload(client, role["id"], f"{n}.pdf", make_pdf(resume_text(n)))["candidate_id"]
        for n in ("backend_02_ben.txt", "backend_01_ava.txt")
    ]
    for i in ids:
        _analyze(client, i)
    listed = client.get(f"/api/roles/{role['id']}/candidates").json()
    assert [c["id"] for c in listed] == ids  # upload order, not score order
    kafka = next(c for c in role["criteria"] if "Kafka" in c["keywords"])
    filtered = client.get(
        f"/api/roles/{role['id']}/candidates", params={"criterion_id": kafka["id"], "evidence_status": "supported"}
    ).json()
    assert [c["id"] for c in filtered] == [ids[1]]


def test_upload_rejections_are_reported_per_file(client: TestClient, role: dict) -> None:
    good = make_pdf(resume_text("backend_01_ava.txt"))
    r = client.post(
        f"/api/roles/{role['id']}/candidates",
        files=[
            ("files", ("ok.pdf", good, "application/pdf")),
            ("files", ("bad.exe", b"MZ\x90\x00", "application/octet-stream")),
            ("files", ("fake.pdf", b"PK\x03\x04", "application/pdf")),
            ("files", ("dup.pdf", good, "application/pdf")),
        ],
    )
    results = r.json()["results"]
    assert [x["ok"] for x in results] == [True, False, False, False]
    assert [x["error_code"] for x in results[1:]] == ["unsupported_type", "content_mismatch", "duplicate"]


def test_validation_error_format(client: TestClient) -> None:
    r = client.post("/api/roles", json={"title": "x", "description": "short", "extra": 1})
    assert r.status_code == 422
    body = r.json()["error"]
    assert body["code"] == "validation_error" and body["fields"]


def test_not_found_format(client: TestClient) -> None:
    r = client.get("/api/candidates/doesnotexist")
    assert r.status_code == 404 and r.json() == {"error": {"code": "not_found", "message": "Candidate not found"}}


def test_payload_too_large(client: TestClient, role: dict) -> None:
    r = client.post(
        f"/api/roles/{role['id']}/candidates",
        content=b"x",
        headers={"content-length": str(200 * 1024 * 1024), "content-type": "multipart/form-data"},
    )
    assert r.status_code == 413


def test_concurrent_run_conflict(client: TestClient, role: dict, db) -> None:  # type: ignore[no-untyped-def]
    from app.models import Run

    cid = upload(client, role["id"], "a.pdf", make_pdf(resume_text("backend_01_ava.txt")))["candidate_id"]
    db.add(Run(candidate_id=cid, role_id=role["id"], status="running", provider="demo", max_steps=10))
    db.commit()
    assert client.post(f"/api/candidates/{cid}/runs").status_code == 409


def test_stage_is_manual_and_validated(client: TestClient, role: dict) -> None:
    cid = upload(client, role["id"], "a.pdf", make_pdf(resume_text("backend_01_ava.txt")))["candidate_id"]
    assert client.patch(f"/api/candidates/{cid}", json={"stage": "interview"}).json()["stage"] == "interview"
    assert client.patch(f"/api/candidates/{cid}", json={"stage": "rejected"}).status_code == 422
    assert client.patch(f"/api/candidates/{cid}", json={"stage": "hired"}).status_code == 422


def test_no_autonomous_decision_endpoints(client: TestClient) -> None:
    paths = " ".join(client.get("/openapi.json").json()["paths"]).lower()
    for word in ("reject", "hire", "shortlist", "rank", "score"):
        assert word not in paths


def test_delete_candidate_removes_file_and_data(client: TestClient, role: dict) -> None:
    from app.config import get_settings

    cid = upload(client, role["id"], "a.pdf", make_pdf(resume_text("backend_01_ava.txt")))["candidate_id"]
    _analyze(client, cid)
    files_before = list(get_settings().upload_dir.iterdir())
    assert client.delete(f"/api/candidates/{cid}").status_code == 204
    assert client.get(f"/api/candidates/{cid}").status_code == 404
    assert len(list(get_settings().upload_dir.iterdir())) == len(files_before) - 1


def test_role_without_criteria_run_fails_clearly(client: TestClient) -> None:
    r = client.post(
        "/api/roles",
        json={"title": "Vague role", "description": "We want a great person to join us.", "extract_criteria": True},
    ).json()
    assert r["criteria"] == []
    cid = upload(client, r["id"], "a.pdf", make_pdf(resume_text("backend_01_ava.txt")))["candidate_id"]
    run_id = client.post(f"/api/candidates/{cid}/runs").json()["id"]
    run = client.get(f"/api/runs/{run_id}").json()
    assert run["status"] == "failed" and "no criteria" in run["error"]


def test_re_extract_criteria_conflict_and_replace(client: TestClient, role: dict) -> None:
    assert client.post(f"/api/roles/{role['id']}/extract-criteria").status_code == 409
    r = client.post(f"/api/roles/{role['id']}/extract-criteria", params={"replace": True})
    assert r.status_code == 200 and len(r.json()["criteria"]) == 5


def test_demo_seed_idempotent(client: TestClient) -> None:
    first = client.post("/api/demo/seed").json()
    assert all(u["ok"] for r in first["roles"] for u in r["uploads"])
    second = client.post("/api/demo/seed").json()
    assert all(r.get("skipped") for r in second["roles"])
    roles = client.get("/api/roles").json()
    assert len(roles) == 2 and all(r["is_synthetic"] for r in roles)


def test_purge_expired(client: TestClient, role: dict, db) -> None:  # type: ignore[no-untyped-def]
    from datetime import UTC, datetime, timedelta

    from app.models import Candidate

    cid = upload(client, role["id"], "a.pdf", make_pdf(resume_text("backend_01_ava.txt")))["candidate_id"]
    cand = db.get(Candidate, cid)
    cand.created_at = datetime.now(UTC) - timedelta(days=400)
    db.commit()
    assert client.post("/api/maintenance/purge-expired").json() == {"deleted_candidates": 1}


def test_jd_unused_helper() -> None:
    assert "Requirements" in BACKEND_JD
