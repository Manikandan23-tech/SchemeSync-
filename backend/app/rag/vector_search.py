"""In-process vector similarity helpers.

Embeddings are stored as JSON float arrays and searched in Python, so the
knowledge base works without pgvector or any separate vector database. The
operations below are order-of-magnitude efficient for the small, verified
corpora this system manages.
"""

from typing import Sequence


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    """Return the cosine similarity between two equal-length vectors."""
    if len(a) != len(b):
        return 0.0
    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for x, y in zip(a, b):
        dot += x * y
        norm_a += x * x
        norm_b += y * y
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / ((norm_a ** 0.5) * (norm_b ** 0.5))


def keyword_overlap(query: str, content: str) -> float:
    """Jaccard-like overlap of non-trivial tokens between query and content."""
    import re

    tokens = lambda text: {  # noqa: E731
        token
        for token in re.findall(r"[a-z0-9]{3,}", text.lower())
        if token not in {"the", "and", "for", "are", "what", "how", "not"}
    }
    query_tokens = tokens(query)
    content_tokens = tokens(content)
    if not query_tokens or not content_tokens:
        return 0.0
    union = query_tokens | content_tokens
    if not union:
        return 0.0
    return len(query_tokens & content_tokens) / len(union)