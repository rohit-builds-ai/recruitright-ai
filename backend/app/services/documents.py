"""Untrusted-file validation, text extraction, and resume sectioning.

Uploaded files are treated as hostile input:
- extension allow-list + magic-byte check (never trust the filename or Content-Type alone)
- size limit, page limit, DOCX zip-bomb guard, encrypted-PDF rejection
- extracted text must meet a minimum length (catches image-only PDFs)
- files are stored under a generated name outside any web root
"""

from __future__ import annotations

import hashlib
import io
import re
import unicodedata
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from app.models import new_id

ALLOWED_EXTENSIONS = {".pdf": "pdf", ".docx": "docx"}
MAX_DOCX_UNCOMPRESSED = 30 * 1024 * 1024
MAX_DOCX_ENTRIES = 2000


class DocumentError(ValueError):
    """Raised for user-correctable document problems. Message is safe to show."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class ExtractedDocument:
    file_type: str
    text: str
    page_count: int | None
    sha256: str
    warnings: list[str] = field(default_factory=list)


def safe_filename(name: str) -> str:
    base = Path(name or "resume").name
    base = unicodedata.normalize("NFKC", base)
    base = re.sub(r"[^\w.\- ]+", "_", base).strip(" .")
    return (base or "resume")[:120]


def detect_type(filename: str, data: bytes) -> str:
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise DocumentError("unsupported_type", "Only PDF and DOCX resumes are supported.")
    kind = ALLOWED_EXTENSIONS[ext]
    if kind == "pdf" and not data.startswith(b"%PDF-"):
        raise DocumentError("content_mismatch", "File content is not a valid PDF.")
    if kind == "docx" and not data.startswith(b"PK\x03\x04"):
        raise DocumentError("content_mismatch", "File content is not a valid DOCX document.")
    return kind


def extract(filename: str, data: bytes, *, max_bytes: int, max_pages: int, min_chars: int) -> ExtractedDocument:
    if not data:
        raise DocumentError("empty_file", "The file is empty.")
    if len(data) > max_bytes:
        raise DocumentError("too_large", f"File exceeds the {max_bytes // (1024 * 1024)} MB limit.")
    kind = detect_type(filename, data)
    pages: int | None
    if kind == "pdf":
        text, pages, warnings = _extract_pdf(data, max_pages)
    else:
        text, pages, warnings = _extract_docx(data)
    text = normalize_text(text)
    if len(text.strip()) < min_chars:
        raise DocumentError(
            "no_text",
            "Too little readable text was found. The file may be scanned/image-only (OCR is not supported) or empty.",
        )
    return ExtractedDocument(
        file_type=kind,
        text=text,
        page_count=pages,
        sha256=hashlib.sha256(data).hexdigest(),
        warnings=warnings,
    )


def _extract_pdf(data: bytes, max_pages: int) -> tuple[str, int, list[str]]:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(data))
    except (PdfReadError, ValueError, OSError) as exc:
        raise DocumentError("corrupt", "The PDF could not be read (it may be corrupted).") from exc
    if reader.is_encrypted:
        raise DocumentError("encrypted", "Password-protected PDFs are not supported.")
    pages = len(reader.pages)
    if pages > max_pages:
        raise DocumentError("too_many_pages", f"Resumes are limited to {max_pages} pages.")
    parts: list[str] = []
    warnings: list[str] = []
    for i, page in enumerate(reader.pages):
        try:
            parts.append(page.extract_text() or "")
        except Exception:  # noqa: BLE001 - pypdf raises many types on malformed pages
            warnings.append(f"Page {i + 1} could not be read and was skipped.")
    if any(not p.strip() for p in parts):
        warnings.append("Some pages contain no extractable text (possibly images).")
    return "\n".join(parts), pages, warnings


def _extract_docx(data: bytes) -> tuple[str, None, list[str]]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            infos = zf.infolist()
            if len(infos) > MAX_DOCX_ENTRIES:
                raise DocumentError("corrupt", "DOCX archive has too many entries.")
            if sum(i.file_size for i in infos) > MAX_DOCX_UNCOMPRESSED:
                raise DocumentError("too_large", "DOCX expands beyond the allowed size.")
            if "word/document.xml" not in zf.namelist():
                raise DocumentError("content_mismatch", "File is not a Word document.")
    except zipfile.BadZipFile as exc:
        raise DocumentError("corrupt", "The DOCX file could not be read.") from exc

    import docx

    try:
        document = docx.Document(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001 - python-docx raises varied errors
        raise DocumentError("corrupt", "The DOCX file could not be read.") from exc
    lines = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            lines.append(" | ".join(cell.text.strip() for cell in row.cells))
    return "\n".join(lines), None, []


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    text = re.sub(r"[  ]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # strip control chars except newline
    text = "".join(ch for ch in text if ch == "\n" or unicodedata.category(ch)[0] != "C")
    return text.strip()


def store_file(upload_dir: Path, data: bytes, file_type: str) -> str:
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored = f"{new_id()}.{file_type}"
    (upload_dir / stored).write_bytes(data)
    return stored


def delete_stored(upload_dir: Path, stored_name: str) -> None:
    path = (upload_dir / stored_name).resolve()
    if path.parent == upload_dir.resolve() and path.exists():
        path.unlink()


# --------------------------------------------------------------------------- sections

SECTION_HEADINGS: dict[str, list[str]] = {
    "summary": ["summary", "profile", "about me", "professional summary", "objective"],
    "experience": [
        "experience",
        "work experience",
        "professional experience",
        "employment",
        "employment history",
        "work history",
        "career history",
    ],
    "skills": ["skills", "technical skills", "core skills", "technologies", "tech stack", "tools"],
    "education": ["education", "academic background", "qualifications"],
    "projects": ["projects", "selected projects", "personal projects", "side projects"],
    "certifications": ["certifications", "certificates", "licenses", "licences"],
}


@dataclass
class Section:
    name: str
    start: int
    end: int


def split_sections(text: str) -> list[Section]:
    """Find section headings (a short line matching a known heading) and their spans."""
    lookup = {h: name for name, heads in SECTION_HEADINGS.items() for h in heads}
    marks: list[tuple[int, str]] = []
    pos = 0
    for line in text.split("\n"):
        key = re.sub(r"[^a-z ]", "", line.strip().lower()).strip()
        if key in lookup and len(line.strip()) <= 40:
            marks.append((pos, lookup[key]))
        pos += len(line) + 1
    sections: list[Section] = []
    if not marks or marks[0][0] > 0:
        sections.append(Section("header", 0, marks[0][0] if marks else len(text)))
    for i, (start, name) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        sections.append(Section(name, start, end))
    return sections


def section_at(sections: list[Section], offset: int) -> str | None:
    for s in sections:
        if s.start <= offset < s.end:
            return s.name
    return None
