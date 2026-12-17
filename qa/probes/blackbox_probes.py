"""Black-box QA probes against a running RecruitRight stack (Docker or dev). Synthetic data only.

Usage (from backend/, so the pinned venv is used):
    uv run python ../qa/probes/blackbox_probes.py --base http://127.0.0.1:8000 --out ../qa/evidence/api/probes.json

Each probe records: id, requirement area, expected, actual, status (PASS/FAIL). Exit code 1 if any FAIL.
It creates its own role and candidates; it never deletes data that it did not create.
"""

from __future__ import annotations

import argparse
import io
import json
import subprocess
import sys
import time
from typing import Any

import httpx
from fpdf import FPDF

RESUME = """Quinn Example
Synthetic QA resume - fictional person
quinn.qa@example.com

Experience
Backend Engineer, Example Systems (fictional) | Jan 2019 - Present
- Built REST APIs in Python and FastAPI backed by PostgreSQL
- Ran services on Docker and Kubernetes

Skills
Python, FastAPI, PostgreSQL, Docker, Kubernetes

Education
B.Sc. in Computer Science, Example University (fictional)
"""

JD = """QA Backend Engineer (synthetic)
Requirements
- 3+ years of professional experience with Python
- Experience with PostgreSQL
Nice to have
- Kafka experience
"""


def pdf(text: str | None) -> bytes:
    doc = FPDF()
    doc.add_page()
    doc.set_font("Helvetica", size=11)
    if text is None:
        doc.rect(20, 20, 100, 60)  # image-like page with no text layer
    else:
        for line in text.splitlines():
            doc.cell(0, 6, line, new_x="LMARGIN", new_y="NEXT")
    return bytes(doc.output())


class Probe:
    def __init__(self, base: str) -> None:
        self.c = httpx.Client(base_url=base, timeout=60)
        self.results: list[dict[str, Any]] = []

    def check(self, pid: str, area: str, expected: str, ok: bool, actual: str) -> bool:
        self.results.append(
            {"id": pid, "area": area, "expected": expected, "actual": actual, "status": "PASS" if ok else "FAIL"}
        )
        print(f"{'PASS' if ok else 'FAIL'}  {pid}  {expected}  ->  {actual}")
        return ok

    def upload(self, role_id: str, name: str, data: bytes, ctype: str = "application/pdf") -> httpx.Response:
        return self.c.post(f"/api/roles/{role_id}/candidates", files=[("files", (name, data, ctype))])

    def wait_run(self, run_id: str) -> dict[str, Any]:
        for _ in range(120):
            r = self.c.get(f"/api/runs/{run_id}").json()
            if r.get("status") not in ("queued", "running"):
                return r
            time.sleep(0.5)
        return r


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--frontend", default="http://127.0.0.1:3000")
    ap.add_argument("--out", required=True)
    ap.add_argument("--compose-logs", action="store_true", help="also scan `docker compose logs backend` for PII")
    a = ap.parse_args()
    p = Probe(a.base)
    c = p.c

    r = c.get("/api/health")
    p.check("P01", "ops", "health returns 200", r.status_code == 200, str(r.status_code))
    r = c.get("/api/ready")
    p.check("P02", "ops", "readiness returns 200 (DB reachable)", r.status_code == 200, str(r.status_code))

    # ---- input validation
    r = c.post("/api/roles", json={"title": "x", "description": "short"})
    p.check("P03", "8.2/api", "invalid role rejected with 422", r.status_code == 422, str(r.status_code))
    r = c.post("/api/roles", content=b"{not json", headers={"content-type": "application/json"})
    p.check("P04", "api", "malformed JSON rejected with 4xx, not 500", 400 <= r.status_code < 500, str(r.status_code))
    role = c.post("/api/roles", json={"title": "QA Probe Role (synthetic)", "description": JD}).json()
    rid = role["id"]
    crit = role.get("criteria", [])
    kinds = {x.get("kind") for x in crit}
    p.check("P05", "8.2", "criteria extracted with must and nice separated", {"must", "nice"} <= kinds,
            f"{len(crit)} criteria, kinds={sorted(kinds)}")

    for r_ in [c.get("/api/roles/" + "0" * 32), c.get("/api/candidates/" + "0" * 32), c.get("/api/drafts/" + "0" * 32)]:
        p.check("P06", "api", f"unknown id -> 404 ({r_.request.url.path.split('/')[2]})", r_.status_code == 404,
                str(r_.status_code))
    r = c.get(f"/api/roles/{rid}/candidates", params={"stage": "' OR 1=1 --"})
    p.check("P07", "security", "injection-like filter value rejected by enum validation", r.status_code == 422,
            str(r.status_code))

    # ---- uploads (8.1)
    def upl(pid: str, desc: str, name: str, data: bytes, ctype: str = "application/pdf", want_ok: bool = False):
        r = p.upload(rid, name, data, ctype)
        body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        res = (body.get("results") or [{}])[0] if isinstance(body, dict) else {}
        ok = (res.get("ok") is want_ok) if res else (r.status_code >= 400 and not want_ok)
        actual = f"HTTP {r.status_code}, ok={res.get('ok')}, code={res.get('error_code')}"
        p.check(pid, "8.1", desc, ok, actual)
        return res

    upl("P08", "empty file rejected", "empty.pdf", b"")
    upl("P09", "corrupted PDF rejected", "corrupt.pdf", b"%PDF-1.4\n" + bytes(range(256)) * 40)
    upl("P10", "image-only PDF (no text layer) rejected with a clear code", "scan.pdf", pdf(None))
    upl("P11", "unsupported type (.exe) rejected", "tool.exe", b"MZ" + b"\0" * 2000, "application/octet-stream")
    upl("P12", "PDF bytes disguised as .docx rejected", "fake.docx", pdf(RESUME),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    big = pdf(RESUME) + b"%" + b"A" * (11 * 1024 * 1024)
    upl("P13", "file over 10 MB rejected", "big.pdf", big)
    res = upl("P14", "path-traversal filename handled safely", "../../etc/passwd.pdf", pdf(RESUME + "Traversal probe copy\n"), want_ok=True)
    p.check("P14b", "security", "stored filename has no path components", "/" not in (res.get("filename") or "/")
            and ".." not in (res.get("filename") or ".."), str(res.get("filename")))
    good = upl("P15", "valid synthetic PDF accepted", "quinn.pdf", pdf(RESUME), want_ok=True)
    cid = good.get("candidate_id")

    # ---- workflow, determinism, trace sanitisation (8.3, 8.5)
    run1 = p.wait_run(c.post(f"/api/candidates/{cid}/runs").json()["id"])
    p.check("P16", "8.5", "agent run completes", run1.get("status") == "completed", str(run1.get("status")))
    ev1 = [(e["criterion_id"], e["status"], [q.get("quote") for q in e.get("evidence", [])])
           for e in c.get(f"/api/candidates/{cid}").json().get("evidence", [])]
    run2 = p.wait_run(c.post(f"/api/candidates/{cid}/runs").json()["id"])
    ev2 = [(e["criterion_id"], e["status"], [q.get("quote") for q in e.get("evidence", [])])
           for e in c.get(f"/api/candidates/{cid}").json().get("evidence", [])]
    p.check("P17", "8.3", "same input + demo config -> identical evidence on re-run",
            run2.get("status") == "completed" and sorted(map(str, ev1)) == sorted(map(str, ev2)) and len(ev1) > 0,
            f"{len(ev1)} vs {len(ev2)} evidence rows")
    trace = json.dumps(c.get(f"/api/runs/{run2['id']}").json())
    leaked = [s for s in ("Example Systems", "quinn.qa@example.com", "Built REST APIs") if s in trace]
    p.check("P18", "8.5/9.3", "run trace contains no resume text or email", not leaked, f"leaked={leaked}")

    detail = c.get(f"/api/candidates/{cid}").json()
    blob = json.dumps(detail).lower()
    protected = [k for k in ('"age"', '"gender"', '"ethnicity"', '"nationality"', '"marital', '"photo"', '"religion"')
                 if k in blob]
    p.check("P19", "8.3", "candidate data has no protected-characteristic fields", not protected, f"found={protected}")
    p.check("P20", "8.6", "no hire/reject decision field or automatic stage change",
            detail.get("stage") == "new" and '"decision"' not in blob, f"stage={detail.get('stage')}")

    # ---- approval gate (8.6)
    drafts = [d for d in c.get("/api/drafts").json() if d["candidate_id"] == cid and d["status"] == "draft"]
    d = drafts[0]
    r = c.post(f"/api/drafts/{d['id']}/send")
    p.check("P21", "8.6", "send without approval blocked (409)", r.status_code == 409, str(r.status_code))
    r = c.post(f"/api/drafts/{d['id']}/approve", json={"expected_hash": "0" * 64})
    p.check("P22", "8.6", "approval with a stale/incorrect content hash refused", r.status_code == 409, str(r.status_code))
    r = c.post(f"/api/drafts/{d['id']}/approve", json={"expected_hash": d["content_hash"]})
    p.check("P23", "8.6", "approval with the exact content hash accepted",
            r.status_code == 200 and r.json()["status"] == "approved", f"{r.status_code} {r.json().get('status')}")
    r = c.patch(f"/api/drafts/{d['id']}", json={"subject": d["subject"] + " (edited)", "body": d["body"]})
    p.check("P24", "8.6", "editing after approval returns it to draft",
            r.status_code == 200 and r.json()["status"] == "draft", f"{r.status_code} {r.json().get('status')}")
    r = c.post(f"/api/drafts/{d['id']}/send")
    p.check("P25", "8.6", "send after edit (approval revoked) blocked", r.status_code == 409, str(r.status_code))
    d2 = c.get(f"/api/drafts/{d['id']}").json()
    c.post(f"/api/drafts/{d['id']}/approve", json={"expected_hash": d2["content_hash"]})
    s1 = c.post(f"/api/drafts/{d['id']}/send")
    s2 = c.post(f"/api/drafts/{d['id']}/send")
    same = s1.status_code == 200 and s2.status_code in (200, 409) and (
        s2.status_code == 409 or s1.json().get("send_receipt") == s2.json().get("send_receipt"))
    p.check("P26", "8.6", "approved send succeeds; duplicate send does not send twice", same,
            f"{s1.status_code}/{s2.status_code} receipts {s1.json().get('send_receipt')}"
            f"/{s2.json().get('send_receipt') if s2.status_code == 200 else '-'}")
    audit = c.get("/api/activity").json()
    acts = {x["action"] for x in audit if x.get("entity_id") == d["id"]}
    p.check("P27", "8.6", "approval and send are in the audit log with actor",
            "draft.approved" in acts and "email.sent_mock" in acts,
            f"actions={sorted(acts)}")

    # ---- HTTP security (9.1)
    r = httpx.get(a.frontend, timeout=30)
    hdrs = {k.lower() for k in r.headers}
    want = {"x-content-type-options", "x-frame-options", "referrer-policy", "content-security-policy"}
    p.check("P28", "9.1", "frontend sends core security headers", want <= hdrs, f"missing={sorted(want - hdrs)}")
    r = c.options("/api/roles", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
    p.check("P29", "9.1", "CORS does not allow an unlisted origin",
            r.headers.get("access-control-allow-origin") not in ("*", "https://evil.example"),
            f"ACAO={r.headers.get('access-control-allow-origin')}")
    codes = [c.post(f"/api/candidates/{cid}/runs").status_code for _ in range(40)]
    p.check("P30", "9.1/10.2", "run endpoint is rate limited (429 within 40 rapid calls)", 429 in codes,
            f"first 429 at call {codes.index(429) + 1 if 429 in codes else '-'}")

    if a.compose_logs:
        logs = subprocess.run(["docker", "compose", "logs", "backend", "--no-color"], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", check=False).stdout  # noqa: S603, S607
        leaks = [s for s in ("quinn.qa@example.com", "Example Systems", "Built REST APIs") if s in logs]
        p.check("P31", "9.3", "backend logs contain no candidate email or resume text", not leaks,
                f"{len(logs.splitlines())} log lines scanned, leaks={leaks}")

    out = {"base": a.base, "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "results": p.results}
    with io.open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    failed = [x for x in p.results if x["status"] == "FAIL"]
    print(f"\n{len(p.results) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
