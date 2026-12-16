"""Load the synthetic demo dataset through the real upload/parse path.

Each text resume is rendered to an actual PDF or DOCX file and passed through
`ingest_resume`, so the demo exercises the same validation and extraction code
as a real upload.
"""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent import tools
from app.config import BACKEND_DIR, Settings
from app.models import Role
from app.providers.demo import DemoProvider
from app.services import audit
from app.services.candidates import ingest_resume

DEMO_DIR = BACKEND_DIR / "demo_data"


def render_pdf(text: str) -> bytes:
    from fpdf import FPDF

    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)
    for line in text.split("\n"):
        safe = line.encode("latin-1", "replace").decode("latin-1")
        if safe.strip():
            pdf.multi_cell(0, 5, safe, new_x="LMARGIN", new_y="NEXT")
        else:
            pdf.ln(3)
    return bytes(pdf.output())


def render_docx(text: str) -> bytes:
    import docx

    document = docx.Document()
    for line in text.split("\n"):
        document.add_paragraph(line)
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


def load_dataset(path: Path = DEMO_DIR) -> dict[str, Any]:
    return json.loads((path / "roles.json").read_text(encoding="utf-8"))


def seed_demo(db: Session, settings: Settings, *, actor: str) -> dict[str, Any]:
    data = load_dataset()
    created: list[dict[str, Any]] = []
    for spec in data["roles"]:
        existing = db.scalar(select(Role).where(Role.title == spec["title"], Role.is_synthetic.is_(True)))
        if existing is not None:
            created.append({"role_id": existing.id, "title": existing.title, "skipped": True})
            continue
        role = Role(title=spec["title"], description=spec["description"], is_synthetic=True)
        db.add(role)
        db.commit()
        # Criteria for the demo always come from the deterministic extractor, so the
        # walkthrough is reproducible even when a live model provider is configured.
        tools.extract_role_criteria(db, None, DemoProvider(), tools.RoleInput(role_id=role.id))
        uploads = []
        for r in spec["resumes"]:
            text = (DEMO_DIR / "resumes" / r["file"]).read_text(encoding="utf-8")
            data_bytes = render_pdf(text) if r["format"] == "pdf" else render_docx(text)
            filename = Path(r["file"]).stem + "." + r["format"]
            res = ingest_resume(db, settings, role, filename, data_bytes, actor=actor, synthetic=True)
            uploads.append(res.model_dump())
        created.append({"role_id": role.id, "title": role.title, "uploads": uploads})
    audit.record(db, actor, "demo.seeded", "system", None, roles=len(created))
    db.commit()
    return {"roles": created, "notice": data["_notice"]}
