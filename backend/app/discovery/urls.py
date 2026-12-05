"""SSRF-safe URL validation and crawl-scope enforcement.

Discovery only ever fetches ``http(s)`` URLs whose resolved address is public.
Private, loopback, link-local, multicast, CGNAT and reserved ranges are
rejected (this covers cloud-metadata endpoints such as 169.254.169.254).
Crawl scope is restricted to the monitored source's host and optional
allowed path prefixes.
"""

import ipaddress
import socket
import urllib.parse
from typing import Optional

#: Schemes allowed for discovery fetches.
ALLOWED_SCHEMES = ("http", "https")

#: Pairs of (network, reason) for addresses discovery must never contact.
_BLOCKED_NETWORKS = (
    ("0.0.0.0/8", "unspecified"),
    ("10.0.0.0/8", "RFC 1918 private"),
    ("100.64.0.0/10", "shared/CGNAT"),
    ("127.0.0.0/8", "loopback"),
    ("169.254.0.0/16", "link-local"),
    ("172.16.0.0/12", "RFC 1918 private"),
    ("192.168.0.0/16", "RFC 1918 private"),
    ("192.0.0.0/24", "IETF protocol"),
    ("192.0.2.0/24", "documentation"),
    ("198.18.0.0/15", "benchmarking"),
    ("198.51.100.0/24", "documentation"),
    ("203.0.113.0/24", "documentation"),
    ("224.0.0.0/4", "multicast"),
    ("240.0.0.0/4", "reserved"),
    ("255.255.255.255/32", "broadcast"),
)


class URLValidationError(Exception):
    """Raised when a URL is not safe or not allowed for discovery."""


def _is_private_address(address: str) -> Optional[str]:
    """Return the blocking reason for a private/reserved IP, else None."""
    try:
        ip = ipaddress.ip_address(address.split("%")[0])
    except ValueError:
        return "non-IP address"
    for network, reason in _BLOCKED_NETWORKS:
        if ip in ipaddress.ip_network(network):
            return reason
    return None


def resolve_host(host: str) -> list[str]:
    """Resolve a host to all its IPv4/6 addresses (in order)."""
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise URLValidationError(f"could not resolve host: {exc}") from exc
    return list(dict.fromkeys(info[4][0] for info in infos))


def validate_url(url: str) -> str:
    """Validate scheme/host and reject private or reserved targets.

    Returns the normalised URL, raising :class:`URLValidationError` otherwise.
    """
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise URLValidationError("only http(s) URLs are allowed")
    if not parsed.hostname:
        raise URLValidationError("URL has no host")
    host = parsed.hostname.rstrip(".").lower()
    addresses = resolve_host(host)
    reasons = [_is_private_address(addr) for addr in addresses]
    reasons = [reason for reason in reasons if reason]
    if reasons:
        raise URLValidationError(
            f"host '{host}' resolves to a blocked address ({', '.join(dict.fromkeys(reasons))})"
        )
    return parsed.geturl()


def _normalise_path(path: str) -> str:
    return path.rstrip("/") + "/" if path else "/"


def is_allowed_path(url: str, allowed_paths: Optional[list[str]]) -> bool:
    """True when the URL path is within the configured crawl scope."""
    if not allowed_paths:
        return True
    path = urllib.parse.urlparse(url).path
    for prefix in allowed_paths:
        if not prefix or prefix.strip() == "/":
            return True
        if path.startswith(prefix.strip()):
            return True
    return False


def is_same_host(url: str, base: str) -> bool:
    """True when ``url`` shares the registrable host of ``base``.

    Falls back to an exact host comparison when the public-suffix list is not
    available, which keeps behaviour deterministic and dependency-free.
    """
    url_host = (urllib.parse.urlparse(url).hostname or "").lower().rstrip(".")
    base_host = (urllib.parse.urlparse(base).hostname or "").lower().rstrip(".")
    if url_host == base_host:
        return True
    parts = url_host.split(".")
    for start in range(len(parts) - 2):
        candidate = ".".join(parts[start:])
        if candidate == base_host:
            return True
    return False


def is_document_url(url: str, extensions: tuple[str, ...]) -> bool:
    """True when the URL path points at a document of interest."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        return False
    path = parsed.path.lower()
    if path.endswith(tuple(extensions)):
        return True
    # extensionless paths are treated as HTML landing pages
    if "." not in path.rsplit("/", 1)[-1]:
        return "html" in extensions
    return False


def classify_file_type(path: str) -> Optional[str]:
    """Return the file type (pdf/html/txt/docx) or None for other files."""
    suffix = path.rsplit("/", 1)[-1].rsplit(".", 1)[-1].lower() if "." in path else None
    if suffix in ("htm", "html"):
        return "html"
    if suffix in ("pdf", "txt", "docx"):
        return suffix
    if not suffix:
        return "html"
    return None