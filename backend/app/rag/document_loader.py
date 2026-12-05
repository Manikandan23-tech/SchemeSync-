"""Document text extraction for PDF, TXT, DOCX and HTML files.

Optional dependencies are imported lazily. TXT and HTML work with the standard
library; PDF requires ``pypdf`` and DOCX requires ``python-docx``. When an
optional dependency is missing the document is marked failed so an admin can
install it and reprocess.
"""

import hashlib
import io
import re
from pathlib import Path
from typing import Optional

from app.rag.text_cleaner import clean_text


class DocumentExtractionError(Exception):
    """Raised when a document cannot be extracted."""


def content_hash(content: bytes | str) -> str:
    """Return a stable sha256 hash for deduplication/change detection."""
    if isinstance(content, str):
        content = content.encode("utf-8")
    return hashlib.sha256(content).hexdigest()


def _extract_txt(raw: bytes) -> str:
    for encoding in ("utf-8", "latin-1"):
        try:
            return raw.decode(encoding)
        except (UnicodeDecodeError, ValueError):
            continue
    raise DocumentExtractionError("Unsupported text encoding")


def _extract_html(raw: bytes) -> str:
    text = _extract_txt(raw)
    text = re.sub(r"(?is)<(script|style).*?</(script|style)>", " ", text)
    text = re.sub(r"(?is)<br\s*/?>", "\n", text)
    text = re.sub(r"(?is)</(p|div|li|h[1-6]|tr)>", "\n", text)
    text = re.sub(r"(?is)<[^>]+>", " ", text)
    return text


def _extract_pdf(raw: bytes) -> str:
    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError as exc:
        raise DocumentExtractionError(
            "PDF extraction requires the 'pypdf' package"
        ) from exc
    try:
        reader = PdfReader(io.BytesIO(raw))
        pages = []
        for index, page in enumerate(reader.pages[:200], start=1):
            pages.append(f"[page {index}]\n{page.extract_text() or ''}")
        return "\n\n".join(pages)
    except Exception as exc:
        raise DocumentExtractionError(f"Could not read PDF: {exc}") from exc


def _extract_docx(raw: bytes) -> str:
    try:
        import io

        from docx import Document as DocxDocument  # type: ignore
    except ImportError as exc:
        raise DocumentExtractionError(
            "DOCX extraction requires the 'python-docx' package"
        ) from exc
    try:
        document = DocxDocument(io.BytesIO(raw))
        parts = [paragraph.text for paragraph in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text for cell in row.cells))
        return "\n".join(parts)
    except Exception as exc:
        raise DocumentExtractionError(f"Could not read DOCX: {exc}") from exc


_EXTRACTORS = {
    "txt": _extract_txt,
    "html": _extract_html,
    "pdf": _extract_pdf,
    "docx": _extract_docx,
}


def supported_types() -> tuple[str, ...]:
    return tuple(_EXTRACTORS)


def extract_text(raw: bytes, document_type: str) -> str:
    """Extract and clean the textual content of an uploaded document."""
    key = (document_type or "txt").lower()
    key = {"htm": "html"}.get(key, key)
    key = key.rsplit(".", 1)[-1]
    extractor = _EXTRACTORS.get(key)
    if extractor is None:
        raise DocumentExtractionError(
            f"Unsupported document type '{document_type}'. "
            f"Supported types: {', '.join(supported_types())}"
        )
    return clean_text(extractor(raw))