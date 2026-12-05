"""Parse HTML/RSS/sitemap content into candidate URLs for discovery."""

import re
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Optional

from app.discovery import urls

_HREF_RE = re.compile(r"""href\s*=\s*["']([^"'#]+)["']""", re.I)
_LOC_RE = re.compile(r"<loc>\s*([^<]+?)\s*</loc>", re.I)
_LINK_RE = re.compile(r"<link>\s*([^<]+?)\s*</link>", re.I)
_ENCLOSURE_RE = re.compile(
    r"<enclosure[^>]*url\s*=\s*[\"']([^\"']+)[\"']", re.I
)

#: Tags whose content is never a candidate document.
_NON_CONTENT_HREFS = (
    "javascript:",
    "mailto:",
    "tel:",
    "sms:",
    "data:",
    "#",
)


def _absolute(base: str, href: str) -> Optional[str]:
    joined = urllib.parse.urljoin(base, href.strip())
    parsed = urllib.parse.urlparse(joined)
    if parsed.scheme.lower() not in urls.ALLOWED_SCHEMES:
        return None
    return joined


def parse_html_links(html_text: str, base_url: str) -> set[str]:
    """Extract absolute http(s) URLs linked from an HTML document."""
    links: set[str] = set()
    for match in _HREF_RE.finditer(html_text):
        href = match.group(1).strip()
        lowered = href.lower()
        if not href or lowered.startswith(_NON_CONTENT_HREFS):
            continue
        absolute = _absolute(base_url, href)
        if absolute:
            links.add(absolute)
    return links


def parse_rss_links(rss_text: str) -> list[dict]:
    """Extract candidate document URLs from an RSS feed.

    Returns ``[{url, title, modified}]`` where ``modified`` is the item's
    pubDate when present. Only items with document-relevant URLs or an
    enclosure are kept.
    """
    entries: list[dict] = []
    try:
        root = ET.fromstring(rss_text)
    except ET.ParseError:
        return entries

    for item in root.iter("item"):
        link = item.findtext("link")
        enclosure = None
        for child in item:
            if child.tag.lower().endswith("enclosure"):
                enclosure = child.get("url")
        url = enclosure or link
        if not url:
            continue
        title = (item.findtext("title") or "Untitled").strip()
        entries.append(
            {
                "url": url.strip(),
                "title": title,
                "modified": None,
                "is_enclosure": bool(enclosure),
            }
        )
    return entries


def parse_sitemap_urls(xml_text: str) -> list[str]:
    """Extract ``<loc>`` URLs from a sitemap index or URL set."""
    urls_out: list[str] = []
    for match in _LOC_RE.finditer(xml_text):
        url = match.group(1).strip()
        if url:
            urls_out.append(url)
    return urls_out


def filter_candidate_urls(
    raw_urls: list[str],
    base_url: str,
    extensions: tuple[str, ...],
    allowed_paths: Optional[list[str]] = None,
    same_host_only: bool = True,
) -> list[str]:
    """Keep only in-scope, document-relevant URLs, deduplicated.

    ``allowed_paths`` is only enforced for URLs on the same host as base.
    """
    seen: set[str] = set()
    out: list[str] = []
    for url in raw_urls:
        stripped = url.strip()
        if not stripped:
            continue
        if same_host_only and not urls.is_same_host(stripped, base_url):
            continue
        if urls.is_same_host(stripped, base_url) and not urls.is_allowed_path(
            stripped, allowed_paths
        ):
            continue
        if not urls.is_document_url(stripped, extensions):
            continue
        if stripped in seen:
            continue
        seen.add(stripped)
        out.append(stripped)
    return out


def candidate_urls_from_content(
    content: bytes,
    content_type: str,
    base_url: str,
    extensions: tuple[str, ...],
    allowed_paths: Optional[list[str]] = None,
) -> list[str]:
    """Return document candidate URLs found in a fetched page/feed/sitemap."""
    text = ""
    try:
        text = content.decode("utf-8", errors="replace")
    except Exception:
        return []
    lowered_type = (content_type or "").lower()
    raw: list[str] = []

    if "rss" in lowered_type or "atom" in lowered_type or text.lstrip().lower().startswith("<?xml"):
        for entry in parse_rss_links(text):
            raw.append(entry["url"])
        raw.extend(parse_sitemap_urls(text))
    else:
        raw.extend(parse_sitemap_urls(text))
        raw.extend(parse_html_links(text, base_url))

    return filter_candidate_urls(
        raw, base_url, extensions, allowed_paths=allowed_paths
    )