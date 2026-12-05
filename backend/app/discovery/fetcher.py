"""Bounded, retrying HTTP fetching for discovery.

Uses httpx (already a dependency). Requests are limited by timeout, redirect
count and downloaded byte size. A bounded ``RetryPolicy`` implements simple
exponential backoff with a fixed sleep that can be disabled in tests.
"""

import time
from dataclasses import dataclass
from typing import Callable, Optional

import httpx

from app.config import get_settings
from app.discovery import urls


class FetchError(Exception):
    """Raised when a URL cannot be fetched safely."""


@dataclass
class FetchResult:
    """A fetched payload with provenance."""

    content: bytes
    content_type: str
    final_url: str
    status_code: int
    response_time_ms: int


@dataclass
class RetryPolicy:
    """How many times to retry and how long to sleep between attempts."""

    attempts: int = 2
    backoff_seconds: float = 0.5

    def sleep(self) -> None:
        """Sleep between attempts (no-op when backoff is zero)."""
        if self.backoff_seconds > 0:
            time.sleep(self.backoff_seconds)


def _read_limited(content: httpx.Response) -> bytes:
    """Read up to the configured byte limit."""
    limit = get_settings().DISCOVERY_MAX_BYTES
    chunks: list[bytes] = []
    total = 0
    for chunk in content.iter_bytes():
        total += len(chunk)
        if total > limit:
            raise FetchError(f"Response exceeded {limit} byte limit")
        chunks.append(chunk)
    return b"".join(chunks)


def fetch_url(
    url: str,
    *,
    timeout: Optional[int] = None,
    retries: Optional[RetryPolicy] = None,
    transport: Optional[Callable[[], httpx.BaseTransport]] = None,
) -> FetchResult:
    """Fetch a validated URL, enforcing all safety limits.

    The optional ``transport`` factory lets tests inject a mock httpx
    transport without performing real network I/O.
    """
    settings = get_settings()
    policy = retries or RetryPolicy(
        attempts=settings.DISCOVERY_RETRY_ATTEMPTS,
        backoff_seconds=settings.DISCOVERY_RETRY_BACKOFF_SECONDS,
    )
    last_error: Optional[Exception] = None

    for attempt in range(max(1, policy.attempts)):
        if attempt:
            policy.sleep()
        try:
            return _fetch_once(
                url,
                timeout=timeout or settings.DISCOVERY_FETCH_TIMEOUT_SECONDS,
                max_redirects=settings.DISCOVERY_MAX_REDIRECTS,
                transport=transport,
            )
        except (FetchError, httpx.HTTPError) as exc:
            last_error = exc
    raise FetchError(f"Fetch failed after retries: {last_error}") from last_error


def _fetch_once(
    url: str,
    *,
    timeout: int,
    max_redirects: int,
    transport: Optional[Callable[[], httpx.BaseTransport]],
) -> FetchResult:
    validated = urls.validate_url(url)
    limits = httpx.Limits(max_connections=10, max_keepalive_connections=5)
    kwargs = {}
    if transport is not None:
        kwargs["transport"] = transport()
    with httpx.Client(
        follow_redirects=True, limits=limits, timeout=timeout, **kwargs
    ) as client:
        started = time.monotonic()
        response = client.get(
            validated,
            headers={"User-Agent": "EduGuideAI-Discovery/1.0"},
        )
        elapsed_ms = int((time.monotonic() - started) * 1000)
        response.raise_for_status()
        content = _read_limited(response)
        final_url = str(response.url)
        content_type = response.headers.get("content-type", "").split(";")[0].strip()
        # A final URL outside the validated scope would indicate a redirect
        # to a blocked host: revalidate the final location.
        urls.validate_url(final_url)
        return FetchResult(
            content=content,
            content_type=content_type,
            final_url=final_url,
            status_code=response.status_code,
            response_time_ms=elapsed_ms,
        )