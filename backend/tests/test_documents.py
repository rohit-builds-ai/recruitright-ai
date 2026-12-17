"""Unit tests: untrusted file validation and text extraction."""

from __future__ import annotations

import io
import zipfile

import pytest

from app.services.documents import DocumentError, extract, safe_filename, split_sections

from .conftest import make_docx, make_pdf, resume_text

LIMITS = {"max_bytes": 10 * 1024 * 1024, "max_pages": 20, "min_chars": 200}


def test_pdf_extracts_text() -> None:
    doc = extract("cv.pdf", make_pdf(resume_text("backend_01_ava.txt")), **LIMITS)
    assert doc.file_type == "pdf"
    assert "FastAPI" in doc.text
    assert doc.page_count == 1


def test_docx_extracts_text() -> None:
    doc = extract("cv.docx", make_docx(resume_text("backend_02_ben.txt")), **LIMITS)
    assert doc.file_type == "docx"
    assert "Flask" in doc.text


@pytest.mark.parametrize(
    ("name", "data", "code"),
    [
        ("cv.txt", b"hello", "unsupported_type"),
        ("cv.exe", b"MZ\x90\x00", "unsupported_type"),
        ("cv.pdf", b"", "empty_file"),
        ("cv.pdf", b"PK\x03\x04 not a pdf", "content_mismatch"),
        ("cv.docx", b"%PDF-1.4 not a docx", "content_mismatch"),
        ("cv.pdf", b"%PDF-1.4 garbage that is not a real pdf", "corrupt"),
    ],
)
def test_rejects_bad_files(name: str, data: bytes, code: str) -> None:
    with pytest.raises(DocumentError) as exc:
        extract(name, data, **LIMITS)
    assert exc.value.code == code


def test_rejects_oversized() -> None:
    with pytest.raises(DocumentError) as exc:
        extract("cv.pdf", b"%PDF-" + b"0" * 2000, max_bytes=1000, max_pages=20, min_chars=10)
    assert exc.value.code == "too_large"


def test_rejects_image_only_or_empty_pdf() -> None:
    from fpdf import FPDF

    pdf = FPDF()
    pdf.add_page()  # blank page: no text layer
    with pytest.raises(DocumentError) as exc:
        extract("scan.pdf", bytes(pdf.output()), **LIMITS)
    assert exc.value.code == "no_text"


def test_rejects_docx_without_document_xml() -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("hello.txt", "x" * 500)
    with pytest.raises(DocumentError) as exc:
        extract("cv.docx", buf.getvalue(), **LIMITS)
    assert exc.value.code == "content_mismatch"


def test_rejects_docx_zip_bomb() -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", "0" * (31 * 1024 * 1024))
    with pytest.raises(DocumentError) as exc:
        extract("cv.docx", buf.getvalue(), **LIMITS)
    assert exc.value.code == "too_large"


def test_rejects_too_many_pages() -> None:
    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_font("Helvetica", size=10)
    for i in range(3):
        pdf.add_page()
        pdf.multi_cell(0, 5, f"Page {i} " + "lorem ipsum " * 40)
    with pytest.raises(DocumentError) as exc:
        extract("cv.pdf", bytes(pdf.output()), max_bytes=LIMITS["max_bytes"], max_pages=2, min_chars=10)
    assert exc.value.code == "too_many_pages"


def test_safe_filename_strips_paths_and_specials() -> None:
    assert safe_filename("../../etc/passwd") == "passwd"
    assert safe_filename("C:\\x\\..\\évil<script>.pdf").endswith(".pdf")
    assert "<" not in safe_filename("a<b>.pdf")
    assert safe_filename("") == "resume"


def test_sections_detected() -> None:
    names = [s.name for s in split_sections(resume_text("backend_01_ava.txt"))]
    assert names[:2] == ["header", "summary"]
    assert {"experience", "skills", "education", "certifications"} <= set(names)


def test_rejects_encrypted_pdf() -> None:
    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    for page in PdfReader(io.BytesIO(make_pdf(resume_text("backend_01_ava.txt")))).pages:
        writer.add_page(page)
    writer.encrypt("secret")
    buf = io.BytesIO()
    writer.write(buf)
    with pytest.raises(DocumentError) as exc:
        extract("locked.pdf", buf.getvalue(), max_bytes=10_000_000, max_pages=20, min_chars=50)
    assert exc.value.code == "encrypted"
