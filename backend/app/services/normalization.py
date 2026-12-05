"""Reusable text/category normalisation helpers for the eligibility engine.

All normalisation is deterministic. Values are lower-cased, trimmed and
whitespace-collapsed. No fuzzy matching is performed.
"""

import re

from typing import Optional

_WHITESPACE_RE = re.compile(r"\s+")
_PUNCTUATION_RE = re.compile(r"[^a-z0-9]+")

# ---------------------------------------------------------------------------
# Generic text
# ---------------------------------------------------------------------------


def normalize_text(value: Optional[str]) -> str:
    """Lower-case, trim and collapse whitespace in a string."""
    if value is None:
        return ""
    return _WHITESPACE_RE.sub(" ", value.strip().lower())


def normalize_token(value: Optional[str]) -> str:
    """Normalise a value to a canonical single token.

    Letters/digits are kept, everything else is dropped. Useful for
    comparing category codes such as "SC", "ST", "MBC".
    """
    if value is None:
        return ""
    return _PUNCTUATION_RE.sub("", normalize_text(value))


def split_values(value: Optional[str]) -> list[str]:
    """Split a comma/slash separated string into trimmed non-empty parts."""
    if not value:
        return []
    return [part.strip() for part in re.split(r"[,/]", value) if part.strip()]


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------


def normalize_state(value: Optional[str]) -> str:
    """Normalise a state name. Exact normalised matching only."""
    return normalize_text(value)


# ---------------------------------------------------------------------------
# Education level
# ---------------------------------------------------------------------------

EDUCATION_LEVEL_ALIASES = {
    "ug": "undergraduate",
    "undergraduate": "undergraduate",
    "bachelor": "undergraduate",
    "bachelors": "undergraduate",
    "bachelor's": "undergraduate",
    "b.sc": "undergraduate",
    "bsc": "undergraduate",
    "b.tech": "undergraduate",
    "btech": "undergraduate",
    "ba": "undergraduate",
    "b.com": "undergraduate",
    "bcom": "undergraduate",
    "be": "undergraduate",
    "pg": "postgraduate",
    "postgraduate": "postgraduate",
    "post-graduate": "postgraduate",
    "master": "postgraduate",
    "masters": "postgraduate",
    "master's": "postgraduate",
    "m.sc": "postgraduate",
    "msc": "postgraduate",
    "m.tech": "postgraduate",
    "mtech": "postgraduate",
    "ma": "postgraduate",
    "m.com": "postgraduate",
    "mcom": "postgraduate",
    "mba": "postgraduate",
    "me": "postgraduate",
    "phd": "doctoral",
    "ph.d": "doctoral",
    "ph. d": "doctoral",
    "doctoral": "doctoral",
    "doctorate": "doctoral",
    "phd student": "doctoral",
    "secondary": "secondary",
    "school": "secondary",
    "higher secondary": "secondary",
    "hsc": "secondary",
    "12th": "secondary",
    "class 12": "secondary",
    "class xii": "secondary",
    "10th": "secondary",
    "class 10": "secondary",
    "class x": "secondary",
    "sslc": "secondary",
    "matric": "secondary",
    "diploma": "diploma",
    "iti": "iti",
    "it i": "iti",
    "integrated": "integrated",
}

#: Canonical education levels used across the application.
EDUCATION_LEVELS = (
    "secondary",
    "undergraduate",
    "postgraduate",
    "doctoral",
    "diploma",
    "iti",
    "integrated",
)


def normalize_education_level(value: Optional[str]) -> str:
    """Normalise a single education level to its canonical form."""
    if value is None:
        return ""
    return EDUCATION_LEVEL_ALIASES.get(normalize_text(value), normalize_text(value))


def normalize_education_level_set(value: Optional[str]) -> set[str]:
    """Return the set of canonical education levels from a comma list."""
    return {normalize_education_level(part) for part in split_values(value) if part}


# ---------------------------------------------------------------------------
# Course
# ---------------------------------------------------------------------------

#: Course phrases that effectively mean "any course".
_ANY_COURSE_PREFIXES = ("all", "any", "approved")


def is_any_course(course: Optional[str]) -> bool:
    """Return True when a course field imposes no meaningful restriction."""
    if course is None:
        return True
    text = normalize_text(course)
    if not text:
        return True
    return text.startswith(_ANY_COURSE_PREFIXES)


_COURSE_STOPWORDS = {
    "a",
    "an",
    "and",
    "approved",
    "at",
    "courses",
    "course",
    "degree",
    "diploma",
    "for",
    "in",
    "including",
    "of",
    "or",
    "other",
    "programmes",
    "programme",
    "programs",
    "program",
    "related",
    "subjects",
    "subject",
    "the",
    "with",
}


def _significant_keywords(course: str) -> list[str]:
    """Extract meaningful keyword tokens from a normalised course string."""
    tokens = [token for token in _PUNCTUATION_RE.sub(" ", course).split() if token]
    keywords = [token for token in tokens if token not in _COURSE_STOPWORDS]
    # De-duplicate while preserving order.
    seen: set[str] = set()
    unique: list[str] = []
    for keyword in keywords:
        if keyword not in seen:
            seen.add(keyword)
            unique.append(keyword)
    return unique


def _variants(keyword: str) -> set[str]:
    """Return plural/singular variants of a keyword for substring matching."""
    variants = {keyword, keyword + "s"}
    if keyword.endswith("s") and len(keyword) > 3:
        variants.add(keyword[:-1])
    return variants


def normalize_course(value: Optional[str]) -> str:
    """Normalise a course string for comparison."""
    return normalize_text(value)


def courses_match(opportunity_course: Optional[str], user_course: Optional[str]) -> bool:
    """Deterministic course matching using substring/keyword overlap.

    Returns True when the opportunity course is effectively unrestricted or
    when a meaningful keyword of the opportunity course appears in the user's
    course string.
    """
    if is_any_course(opportunity_course):
        return True
    if not user_course:
        return False
    opp_norm = normalize_course(opportunity_course)
    user_norm = normalize_course(user_course)
    if not opp_norm:
        return True
    if opp_norm in user_norm or user_norm in opp_norm:
        return True
    for keyword in _significant_keywords(opp_norm):
        if any(variant in user_norm for variant in _variants(keyword)):
            return True
    return False


# ---------------------------------------------------------------------------
# Category
# ---------------------------------------------------------------------------

_CATEGORY_ALIASES = {
    "general": "general",
    "gen": "general",
    "open": "general",
    "sc": "sc",
    "scheduled caste": "sc",
    "st": "st",
    "scheduled tribe": "st",
    "sca": "sca",
    "scc": "scc",
    "sc/a": "sca",
    "sc/c": "scc",
    "bc": "bc",
    "backward class": "bc",
    "bc mbc dnc": "bc",
    "mbc": "mbc",
    "most backward class": "mbc",
    "dnc": "dnc",
    "denotified community": "dnc",
    "obc": "obc",
    "other backward class": "obc",
    "minority": "minority",
    "ews": "ews",
    "economically weaker section": "ews",
    "pwd": "pwd",
    "pwd/d": "pwd",
}


def normalize_category(value: Optional[str]) -> str:
    """Normalise a category/caste code to a canonical token."""
    if value is None:
        return ""
    text = normalize_text(value)
    return _CATEGORY_ALIASES.get(text, normalize_token(text))


def normalize_category_set(value: Optional[str]) -> set[str]:
    """Return the set of canonical categories from a comma list."""
    return {normalize_category(part) for part in split_values(value) if part}


# ---------------------------------------------------------------------------
# Gender
# ---------------------------------------------------------------------------

_GENDER_ALIASES = {
    "m": "male",
    "male": "male",
    "boy": "male",
    "boys": "male",
    "man": "male",
    "men": "male",
    "f": "female",
    "female": "female",
    "girl": "female",
    "girls": "female",
    "woman": "female",
    "women": "female",
    "other": "other",
    "non-binary": "other",
    "nonbinary": "other",
    "trans": "other",
    "transgender": "other",
}


def normalize_gender(value: Optional[str]) -> str:
    """Normalise a gender value to a canonical token."""
    if value is None:
        return ""
    return _GENDER_ALIASES.get(normalize_text(value), normalize_text(value))


# ---------------------------------------------------------------------------
# Institution type
# ---------------------------------------------------------------------------

_INSTITUTION_ALIASES = {
    "govt": "government",
    "gov": "government",
    "government": "government",
    "public": "government",
    "government aided": "government-aided",
    "govt aided": "government-aided",
    "govt-aided": "government-aided",
    "government-aided": "government-aided",
    "aided": "government-aided",
    "private": "private",
    "unaided": "private",
    "self financing": "private",
    "self-financing": "private",
}

#: Closed set of institution types that can be compared definitively.
INSTITUTION_TYPES = ("private", "government", "government-aided")

#: Phrases that indicate an accreditation marker rather than a type.
_ACCREDITATION_MARKERS = (
    "aicte",
    "accredited",
    "approved",
    "recognised",
    "recognized",
    "nba",
    "ncte",
)


def normalize_institution(value: Optional[str]) -> str:
    """Normalise an institution type value to a canonical token."""
    if value is None:
        return ""
    return _INSTITUTION_ALIASES.get(normalize_text(value), normalize_text(value))


def is_accreditation_marker(value: Optional[str]) -> bool:
    """Return True when an institution value is an accreditation marker
    (e.g. "AICTE-approved") rather than a type that can be compared."""
    text = normalize_text(value)
    return any(marker in text for marker in _ACCREDITATION_MARKERS)
