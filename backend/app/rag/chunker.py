"""Section-aware chunking for knowledge documents.

Documents are split primarily on logical headings (Eligibility, Benefits,
Documents Required, ...) so that questions about a section retrieve the whole
section. Very long sections fall back to fixed-size windows with overlap to
avoid cutting across unrelated content. Both sizes are configurable.
"""

import re
from typing import Optional

from app.config import get_settings

#: Standard section headings used in verified scholarship/scheme documents.
SECTION_HEADINGS = [
    "Eligibility Criteria",
    "Eligibility",
    "Benefits",
    "Scholarship Amount",
    "Documents Required",
    "Application Process",
    "How to Apply",
    "Deadline",
    "Last Date to Apply",
    "Provider",
    "Important Conditions",
    "Terms and Conditions",
    "Contact Details",
    "Overview",
    "About",
]

_HEADING_RE = re.compile(
    r"^(?P<heading>(?:"
    + "|".join(re.escape(h) for h in SECTION_HEADINGS)
    + r")\s*:?\s*)$",
    re.IGNORECASE,
)


def _defaults() -> tuple[int, int]:
    settings = get_settings()
    return settings.RAG_CHUNK_SIZE, settings.RAG_CHUNK_OVERLAP


def split_sections(text: str) -> list[dict]:
    """Split cleaned text into (section, content) blocks by heading."""
    if not text.strip():
        return []
    sections: list[dict] = []
    current_heading: Optional[str] = None
    current_lines: list[str] = []

    def flush() -> None:
        if current_lines:
            sections.append(
                {
                    "section": current_heading or "General",
                    "content": "\n".join(current_lines).strip(),
                }
            )

    for line in text.split("\n"):
        match = _HEADING_RE.match(line.strip())
        if match:
            flush()
            current_heading = match.group("heading").rstrip(":").strip()
            current_lines = []
        else:
            current_lines.append(line)
    flush()
    return [block for block in sections if block["content"]]


def _window_chunks(text: str, size: int, overlap: int) -> list[str]:
    """Fallback fixed-size chunking with overlap (on word boundaries)."""
    words = text.split()
    if not words:
        return []
    if len(words) <= size:
        return [" ".join(words)]
    step = max(size - overlap, 1)
    chunks: list[str] = []
    start = 0
    while start < len(words):
        piece = " ".join(words[start : start + size])
        if piece.strip():
            chunks.append(piece.strip())
        start += step
        if len(chunks) > 500:
            break
    return chunks


def chunk_document(
    text: str,
    content_hash: Optional[str] = None,
    chunk_size: Optional[int] = None,
    chunk_overlap: Optional[int] = None,
) -> list[dict]:
    """Chunk a cleaned document into records with section and page metadata.

    Each returned dict has ``content``, ``section`` and ``page_number``.
    """
    size = chunk_size or _defaults()[0]
    overlap = chunk_overlap or _defaults()[1]

    chunks: list[dict] = []
    for block in split_sections(text):
        content = block["content"]
        if len(content.split()) > size:
            for piece in _window_chunks(content, size, overlap):
                chunks.append(
                    {"content": piece, "section": block["section"], "page_number": None}
                )
        else:
            chunks.append(
                {"content": content, "section": block["section"], "page_number": None}
            )
    return chunks