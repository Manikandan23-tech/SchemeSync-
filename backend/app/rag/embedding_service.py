"""Embedding generation with provider abstraction.

Preferred providers:
  - openai   -> text-embedding-3-small (or EMBEDDING_MODEL / EMBEDDING_API_KEY)

When no ``EMBEDDING_API_KEY`` is configured, embeddings come from a
deterministic local hashing model (character n-grams projected onto a fixed
dimension) so the whole RAG pipeline works offline and without keys. Provider
keys are read server-side only and never exposed to the browser.

Embeddings are cached by content hash so identical text is never embedded
twice within a process.
"""

import hashlib
import math
import re
from typing import Optional

from app.config import get_settings

LOCAL_EMBEDDING_DIM = 384

_TOKEN_RE = re.compile(r"[a-z0-9]+", re.I)


class _HashEmbedder:
    """Deterministic word + character n-gram hashing embedder (normalised)."""

    def __init__(self, dim: int = LOCAL_EMBEDDING_DIM) -> None:
        self.dim = dim

    def _place(self, token: str) -> int:
        return int(hashlib.md5(token.encode("utf-8")).hexdigest(), 16) % self.dim

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        lowered = text.lower()
        tokens = _TOKEN_RE.findall(lowered)
        for token in tokens:
            if len(token) < 2:
                continue
            vector[self._place(token)] += 2.0
            for n in (2, 3):
                grams = {
                    lowered[i : i + n]
                    for i in range(len(lowered) - n + 1)
                    if lowered[i : i + n].strip()
                }
                for gram in list(grams)[:64]:
                    vector[self._place(gram)] += 0.5
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            return vector
        return [value / norm for value in vector]


_hash_embedder = None


def _local_embedder() -> "_HashEmbedder":
    global _hash_embedder
    if _hash_embedder is None:
        _hash_embedder = _HashEmbedder()
    return _hash_embedder


def is_local_fallback() -> bool:
    """True when no remote embedding provider is configured."""
    settings = get_settings()
    return not bool(settings.EMBEDDING_API_KEY or settings.EMBEDDING_PROVIDER)


def _provider_embed(texts: list[str], model: str) -> Optional[list[list[float]]]:
    settings = get_settings()
    provider = settings.EMBEDDING_PROVIDER.strip().lower()
    if provider == "openai":
        try:
            from openai import OpenAI  # type: ignore
        except ImportError:
            return None
        client = OpenAI(api_key=settings.EMBEDDING_API_KEY)
        response = client.embeddings.create(model=model or "text-embedding-3-small", input=texts)
        return [item.embedding for item in response.data]
    if provider in ("anthropic", "claude") and model.startswith(("voyage", "text-embedding")):
        return None  # not supported via the chat client
    return None


_embed_cache: dict[str, list[float]] = {}


def embed_text(text: str) -> list[float]:
    """Embed a single text, using the provider when configured."""
    settings = get_settings()
    if not is_local_fallback():
        vectors = _provider_embed([text], settings.EMBEDDING_MODEL)
        if vectors:
            return vectors[0]
    key = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if key not in _embed_cache:
        _embed_cache[key] = _local_embedder().embed(text)
    return list(_embed_cache[key])


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts, caching identical content."""
    settings = get_settings()
    if not is_local_fallback():
        vectors = _provider_embed(texts, settings.EMBEDDING_MODEL)
        if vectors:
            return vectors
    return [embed_text(text) for text in texts]