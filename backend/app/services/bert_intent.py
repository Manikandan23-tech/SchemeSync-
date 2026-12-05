"""BERT intent classifier (optional ML enhancement).

This module only predicts the *intent label* of a user message. It never
touches requirement extraction, eligibility, match scores or rankings — those
stay deterministic (see ``intent.py`` and ``recommendation.py``).

Every entry point is fail-soft: when the model is not trained yet, the
dependencies are missing, or the prediction is under the confidence
threshold, the caller receives ``None`` and falls back to the rule-based
engine, so chat keeps working with no ML stack installed.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Optional

from app.config import get_settings

logger = logging.getLogger(__name__)

#: Repository root (the directory that contains ``app/`` and ``models/``).
BACKEND_ROOT = Path(__file__).resolve().parents[2]

_lock = threading.Lock()
_cache: Optional[dict] = None
_load_attempted = False
_load_error: Optional[str] = None


def model_dir() -> Path:
    """Resolve the model directory (absolute or relative to the backend root)."""
    configured = Path(get_settings().BERT_INTENT_MODEL_DIR)
    return configured if configured.is_absolute() else BACKEND_ROOT / configured


def is_trained() -> bool:
    """Return True when a saved model exists on disk."""
    path = model_dir()
    return (path / "config.json").exists()


def is_available() -> bool:
    """Return True when classification can actually run right now."""
    if not get_settings().BERT_INTENT_ENABLED:
        return False
    if not is_trained():
        return False
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401
    except Exception:  # pragma: no cover - depends on environment
        return False
    return True


def _ensure_loaded() -> Optional[dict]:
    """Lazily load the model exactly once. Returns None when unusable."""
    global _cache, _load_attempted, _load_error
    if _cache is not None:
        return _cache
    if _load_attempted:
        return None
    with _lock:
        if _cache is not None:
            return _cache
        if _load_attempted:
            return None
        _load_attempted = True
        try:
            import torch
            from transformers import (
                AutoModelForSequenceClassification,
                AutoTokenizer,
            )

            path = model_dir()
            tokenizer = AutoTokenizer.from_pretrained(str(path))
            model = AutoModelForSequenceClassification.from_pretrained(str(path))
            model.eval()
            id2label = {int(k): str(v) for k, v in model.config.id2label.items()}
            _cache = {
                "tokenizer": tokenizer,
                "model": model,
                "id2label": id2label,
                "torch": torch,
            }
            logger.info("BERT intent classifier loaded from %s", path)
        except Exception as exc:  # pragma: no cover - depends on environment
            _load_error = str(exc)
            logger.warning("BERT intent classifier unavailable: %s", exc)
            return None
    return _cache


def last_error() -> Optional[str]:
    """Return the last load failure (diagnostics only)."""
    return _load_error


def classify_intent(text: str) -> Optional[tuple[str, float]]:
    """Classify ``text`` and return ``(intent_label, confidence)``.

    Returns ``None`` when the classifier is unavailable or the prediction is
    less confident than ``BERT_INTENT_MIN_CONFIDENCE`` — callers should then
    use the rule-based engine.
    """
    if not get_settings().BERT_INTENT_ENABLED:
        return None
    if not text or not text.strip():
        return None

    loaded = _ensure_loaded()
    if loaded is None:
        return None

    settings = get_settings()
    tokenizer = loaded["tokenizer"]
    model = loaded["model"]
    torch = loaded["torch"]

    try:
        inputs = tokenizer(
            text,
            return_tensors="pt",
            truncation=True,
            max_length=settings.BERT_INTENT_MAX_LENGTH,
        )
        with torch.no_grad():
            logits = model(**inputs).logits
        probabilities = torch.softmax(logits, dim=-1)[0]
        index = int(torch.argmax(probabilities).item())
        confidence = float(probabilities[index].item())
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("BERT intent inference failed: %s", exc)
        return None

    if confidence < settings.BERT_INTENT_MIN_CONFIDENCE:
        return None

    label = loaded["id2label"].get(index)
    if label is None:  # pragma: no cover - defensive
        return None
    return label, confidence


def reset_cache() -> None:
    """Drop the loaded model (used by tests to force a reload)."""
    global _cache, _load_attempted, _load_error
    with _lock:
        _cache = None
        _load_attempted = False
        _load_error = None
