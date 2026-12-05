"""On-disk storage of fetched discovery payloads.

Historical versions are retained under ``DATA_DIR/discovery/<hash>`` so they
remain available for re-processing and audit even after a later version
replaces the active document.
"""

from pathlib import Path
from typing import Optional

from app.config import get_settings


def _discovery_dir() -> Path:
    return Path(get_settings().DATA_DIR) / "discovery"


def save_payload(content_hash: str, content: bytes) -> str:
    """Persist a payload and return its relative path."""
    directory = _discovery_dir()
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{content_hash}.bin"
    path.write_bytes(content)
    return str(path)


def load_payload(path: str) -> Optional[bytes]:
    """Read a stored payload back as bytes (or None when missing)."""
    try:
        return Path(path).read_bytes()
    except (OSError, ValueError):
        return None


def delete_payload(path: str) -> None:
    """Best-effort removal of a stored payload."""
    try:
        Path(path).unlink(missing_ok=True)  # type: ignore[attr-defined]
    except OSError:
        pass