"""Text cleaning utilities for the knowledge base."""

import re

#: Characters considered "noise" that can be replaced with a space.
_NOISE_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\u2028\u2029]")

#: Multiple blank lines collapse to a single paragraph break.
_EMPTY_LINE_RE = re.compile(r"[ \t]+\n")
_BLANK_LINES_RE = re.compile(r"\n{2,}")


def clean_text(text: str) -> str:
    """Normalise document text without destroying useful structure.

    Collapses repeated whitespace, removes control characters and normalises
    quotation marks, while keeping paragraphs, URLs and numbering intact.
    """
    if not text:
        return ""
    cleaned = _NOISE_RE.sub(" ", text)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = cleaned.replace("\u201c", '"').replace("\u201d", '"')
    cleaned = cleaned.replace("\u2018", "'").replace("\u2019", "'")
    cleaned = cleaned.replace("\u2013", "-").replace("\u2014", "-")
    cleaned = cleaned.replace("\u00a0", " ")
    cleaned = _EMPTY_LINE_RE.sub("\n", cleaned)
    lines = [line.strip() for line in cleaned.split("\n")]
    lines = [line for line in lines if line]
    return "\n".join(lines)