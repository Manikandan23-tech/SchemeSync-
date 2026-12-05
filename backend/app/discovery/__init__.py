"""Source discovery, validation and admin workflows (Phase 6).

Modules:
  urls        - SSRF-safe URL validation and crawl-scope checks
  fetcher     - bounded, retrying HTTP fetching
  parser      - candidate-URL extraction from HTML/RSS/sitemaps
  extractor   - deterministic (rule-based) structured extraction
  validator   - deterministic validation rules / decisions
  duplicates  - duplicate detection against known opportunities
  changes     - field change detection vs. published records
  pipeline    - end-to-end source checks and admin approval flows
  scheduler   - due-source selection and scheduled runs
  service     - data-access helpers for the new models
"""

from app.discovery.constants import (  # noqa: F401
    LIFECYCLE_ARCHIVED,
    LIFECYCLE_DRAFT,
    LIFECYCLE_EXPIRED,
    LIFECYCLE_PUBLISHED,
    LIFECYCLE_REJECTED,
    LIFECYCLE_REVIEW_REQUIRED,
    LIFECYCLE_VALIDATION_PENDING,
    LIFECYCLE_VERIFIED,
)