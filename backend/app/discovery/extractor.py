"""Deterministic structured extraction from discovered documents.

Extracts Opportunity-shaped fields from free text using explicit rules so
results are reproducible and testable without any LLM. Every extracted field
is accompanied by a per-field confidence (0..1). Fields that cannot be
extracted are simply absent (null), never guessed. An optional LLM refinement
step (``refine_with_llm``) may be wired in later without changing this API.
"""

import re
from typing import Optional

from app.models import OPPORTUNITY_TYPES
from app.services.normalization import normalize_text

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

_RE_RS_AMOUNT = re.compile(
    r"(?:₹|rs\.?|inr|rupees)\s?([\d][\d,]*\.?\d*)(?:\s?(?:per|a)?\s?(?:year|annum|month|lakh|lac|thousand|ks?))?",
    re.I,
)
_RE_PLAIN_AMOUNT = re.compile(
    r"[\d][\d,]*\.?\d*\s?(?:lakh|lac)\b", re.I,
)
_RE_PERCENT = re.compile(
    r"([\d]{1,3}(?:\.\d{1,2})?)\s*(?:%|percent)\b",
    re.I,
)
_RE_INCOME_LABEL = re.compile(
    r"\b(?:annual|family|parental|parent's|total|combined|gross|monthly)?\s*(?:family\s+)?income\b",
    re.I,
)
_RE_BENEFIT_LABEL = re.compile(
    r"\b(?:scholarship\s+(?:amount|of)|grant\s+of|stipend|financial\s+assistance|assistance|benefit|award|amount)\b",
    re.I,
)
_RE_DEADLINE_LABEL = re.compile(
    r"\b(?:deadline|last\s+date|closing\s+date|due\s+date|apply\s+by|last\s+day|closes?)\b",
    re.I,
)
_RE_AGE = re.compile(r"\bage\b", re.I)

INDIAN_STATES = (
    "andhra pradesh", "arunachal pradesh", "assam", "bihar", "chhattisgarh",
    "goa", "gujarat", "haryana", "himachal pradesh", "jharkhand",
    "karnataka", "kerala", "madhya pradesh", "maharashtra", "manipur",
    "meghalaya", "mizoram", "nagaland", "odisha", "orissa", "punjab",
    "rajasthan", "sikkim", "tamil nadu", "telangana", "tripura",
    "uttar pradesh", "uttarakhand", "west bengal",
)

_EDUCATION_KEYWORDS = {
    "undergraduate": "Undergraduate",
    "under-graduate": "Undergraduate",
    "ug ": "Undergraduate",
    "postgraduate": "Postgraduate",
    "post-graduate": "Postgraduate",
    "pg ": "Postgraduate",
    "masters": "Postgraduate",
    "master's": "Postgraduate",
    "diploma": "Diploma",
    "12th": "Class 12",
    "higher secondary": "Class 12",
    "graduation": "Undergraduate",
    "10th": "Class 10",
    "matriculation": "Class 10",
    "doctorate": "Doctorate",
    "phd": "Doctorate",
    "ph.d": "Doctorate",
}

_CATEGORY_KEYWORDS = (
    "sc ", "st ", "obc ", "ews ", "pwd ", "minority", "general", "economically weaker",
)

_COURSE_KEYWORDS = (
    "b.tech", "btech", "engineering", "b.e.", "m.tech", "mtech", "msc", "m.sc",
    "bsc", "b.sc", "mba", "ba ", "b.a.", "mbbs", "nursing", "education", "arts ",
    "science", "commerce", "law", "architecture", "pharmacy", "agriculture",
    "journalism", "social work", "computer",
)

_PROVIDER_LABELS = (
    "ministry", "department", "government of", "national", "board", "university",
    "corporation", "foundation", "trust ", "centre", "center", "commission",
    "bank", "institute", "awards", "council",
)

_TYPE_KEYWORDS = (
    ("fellowship", "fellowship"),
    ("research fellowship", "fellowship"),
    ("jrf", "fellowship"),
    ("grant", "grant"),
    ("education loan", "education_loan"),
    ("loan scheme", "education_loan"),
    ("loan", "education_loan"),
    ("scheme", "government_scheme"),
    ("yojana", "government_scheme"),
)


def _extract_numbers(text: str) -> list[int]:
    return [int(m.group(0).replace(",", "")) for m in re.finditer(r"\d{1,3}(?:,\d{3})+|\d+", text)]


def _parse_date(d: int, m: int, y: int) -> Optional[str]:
    if d == 0 or d > 31 or m == 0 or m > 12:
        return None
    if y in range(0, 100):
        y = 2000 + y
    if y < 1900 or y > 2200:
        return None
    try:
        from datetime import date

        return f"{date(y, m, d).isoformat()}"
    except ValueError:
        return None


def _find_dates(text: str) -> list[tuple[str, int]]:
    """Return (iso_date, position) candidates from common Indian date formats."""
    found: list[tuple[str, int]] = []
    for match in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(january|february|march|april|may|june|july|august|september|october|november|december)[a-z]*\s+(\d{2,4})\b", text, re.I):
        d, m, y = int(match.group(1)), _MONTHS[match.group(2)[:3].lower()], int(match.group(3))
        iso = _parse_date(d, m, y)
        if iso:
            found.append((iso, match.start()))
    for match in re.finditer(r"\b(january|february|march|april|may|june|july|august|september|october|november|december)[a-z]*\s+(\d{1,2})(?:st|nd|rd|th)?\s*,?\s+(\d{2,4})\b", text, re.I):
        d, m, y = int(match.group(2)), _MONTHS[match.group(1)[:3].lower()], int(match.group(3))
        iso = _parse_date(d, m, y)
        if iso:
            found.append((iso, match.start()))
    for match in re.finditer(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b", text):
        d, m, y = int(match.group(1)), int(match.group(2)), int(match.group(3))
        if d > 12 and m <= 12:  # dd/mm/yyyy
            d, m = m, d
        iso = _parse_date(d, m, y)
        if iso:
            found.append((iso, match.start()))
    return found


def _paragraphs(text: str) -> list[str]:
    parts = re.split(r"\n{2,}", text)
    return [p.strip() for p in parts if p.strip()]


def _first_sentence(text: str) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= 420:
        return cleaned
    return cleaned[:420].rstrip() + "..."


def _lines_below(text: str, heading: str, limit: int = 12) -> str:
    """Return the bullet-like lines under a heading (for documents list)."""
    lowered = text.lower()
    heading_lowering = heading.lower()
    index = lowered.find(heading_lowering)
    if index == -1:
        return ""
    window = text[index:index + 1200]
    lines = []
    for line in re.split(r"\n", window)[1:]:
        stripped = line.strip()
        if not stripped:
            if lines:
                break
            continue
        if re.match(r"^\s*(?:•|-|·|\d+[.)])", stripped) or (len(stripped) < 220 and not stripped.endswith(".") and lines):
            lines.append(stripped)
        elif not lines:
            continue
        else:
            break
        if len(lines) >= limit:
            break
    return "\n".join(lines)


def _clean_deadline(text: str) -> Optional[str]:
    """Find the deadline date nearest a deadline label, otherwise any date."""
    deadline_matches = [(m.start(), m.start() + len(m.group(0))) for m in _RE_DEADLINE_LABEL.finditer(text)]
    dates = _find_dates(text)
    if not dates:
        return None
    if deadline_matches:
        best = None
        best_gap = None
        for iso, pos in dates:
            for start, end in deadline_matches:
                gap = min(abs(pos - end), abs(pos - start))
                if pos < start - 400:  # a date well before the label is unrelated
                    continue
                if best_gap is None or gap < best_gap:
                    best_gap = gap
                    best = iso
        if best:
            return best
    return dates[0][0]


def _extract_provider(text: str) -> Optional[str]:
    lower = text.lower()
    for label in _PROVIDER_LABELS:
        index = lower.find(label)
        if index == -1:
            continue
        snippet = text[index:index + 140].split("\n")[0].strip(" :-|")
        words = snippet.split()
        if words:
            return " ".join(words[:8])
    return None


def _infer_type(text: str) -> Optional[tuple[str, float]]:
    lower = text.lower()
    for keyword, opp_type in _TYPE_KEYWORDS:
        if keyword in lower:
            confidence = 0.9 if opp_type != "education_loan" else 0.7
            return opp_type, confidence
    return None


def _extract_amount(text: str, label_re) -> Optional[tuple[float, float]]:
    """Return (value, confidence) for a rupee amount near a label."""
    label = label_re.search(text)
    if label:
        window = text[max(0, label.start() - 80): label.start() + 300]
        for match in _RE_RS_AMOUNT.finditer(window):
            raw = match.group(1)
            value = float(raw.replace(",", ""))
            multiplier = 1.0
            tail = window[match.end(): match.end() + 12].lower()
            if "lakh" in tail or "lac" in tail or "lakh" in match.group(0).lower():
                multiplier = 100000
            return value * multiplier, 0.75
    for match in _RE_PLAIN_AMOUNT.finditer(text):
        raw = match.group(0)
        value = float(raw.split()[0].replace(",", ""))
        return value * 100000, 0.6
    return None


def _extract_income(text: str) -> Optional[tuple[float, float]]:
    result = _extract_amount(text, _RE_INCOME_LABEL)
    if result:
        value, conf = result
        return value, min(0.8, conf)
    # bare "Rs X per annum" text may still be an income cap
    for match in _RE_RS_AMOUNT.finditer(text):
        raw = match.group(1)
        tail = text[match.end(): match.end() + 40].lower()
        if "annum" in tail or "per year" in tail or "annual" in tail:
            return float(raw.replace(",", "")), 0.5
    return None


def _extract_benefit(text: str) -> Optional[tuple[str, float]]:
    label = _RE_BENEFIT_LABEL.search(text)
    if not label:
        return None
    window = text[label.start(): label.start() + 300]
    for match in _RE_RS_AMOUNT.finditer(window):
        raw = match.group(1)
        value = float(raw.replace(",", ""))
        tail = window[match.end(): match.end() + 16].lower()
        if "lakh" in tail or "lac" in tail:
            value *= 100000
            if value >= 100000:
                text_value = f"₹{value / 100000:.1f} lakh"
            else:
                text_value = f"₹{int(value):,}"
        elif value >= 1000:
            text_value = f"₹{int(value):,}"
        else:
            text_value = f"₹{value:.0f}"
        context = " ".join(window[:80].split())
        return f"{text_value} ({context})", 0.7
    return None


def _extract_percentage(text: str) -> Optional[tuple[float, float]]:
    contexts = ("minimum", "required", "aggregate", "overall", "marks", "percentage", "score", "criteria")
    best = None
    for match in _RE_PERCENT.finditer(text):
        window = text[max(0, match.start() - 60): match.start() + 20].lower()
        if any(context in window for context in contexts):
            candidate = (float(match.group(1)), 0.75)
            if best is None or candidate[0] > best[0]:
                best = candidate
    return best


def _extract_age(text: str) -> tuple[Optional[int], Optional[int], float]:
    best = None
    for match in _RE_AGE.finditer(text):
        window = text[match.start(): match.start() + 90]
        numbers = _extract_numbers(window)
        if not numbers:
            continue
        if "between" in window and len(numbers) >= 2:
            ages = numbers[:2]
            best = (min(ages), max(ages), 0.8)
        elif len(numbers) >= 2 and re.search(r"\d{1,2}\s*(?:-|to|and)\s*\d{1,2}", window):
            ages = numbers[:2]
            best = (min(ages), max(ages), 0.8)
        elif "minimum" in window or "above" in window:
            best = (numbers[0], None, 0.7)
        else:
            best = (numbers[0], None, 0.5)
        break
    if best is None:
        return None, None, 0.0
    age_min, age_max, conf = best
    if age_max is not None and age_max < age_min:
        age_max = None
    if age_min is not None and age_min > 60:
        age_min = None
    if age_max is not None and age_max > 60:
        age_max = None
    required = any(v is not None for v in (age_min, age_max))
    return age_min, age_max, conf if required else 0.0


def _extract_education_level(text: str) -> Optional[tuple[str, float]]:
    lower = " " + normalize_text(text) + " "
    for keyword, level in _EDUCATION_KEYWORDS.items():
        if keyword in lower:
            return level, 0.85
    return None


def _extract_course(text: str) -> Optional[str]:
    lower = text.lower()
    for keyword in _COURSE_KEYWORDS:
        if keyword in lower:
            return keyword.strip().upper() or None
    return None


def _extract_state(text: str) -> Optional[str]:
    lower = " " + text.lower() + " "
    for state in INDIAN_STATES:
        if " " + state + " " in lower or lower.endswith(state):
            return state.title()
    return None


def _extract_category(text: str) -> Optional[str]:
    lower = " " + text.lower() + " "
    for category in _CATEGORY_KEYWORDS:
        if category.strip() in lower:
            return category.strip().upper()
    return None


def _extract_gender(text: str) -> Optional[str]:
    lower = text.lower()
    if re.search(r"\b(?:girls|women|female)\b", lower):
        if re.search(r"\b(?:boys|men?|male)\b", lower):
            return None
        return "female"
    if re.search(r"\b(?:boys|male)\b", lower):
        return "male"
    return None


def _extract_documents(text: str) -> Optional[list[str]]:
    for heading in ("documents required", "required documents", "attachments required", "list of documents", "documents to be"):
        lines = _lines_below(text, heading)
        if lines:
            return [line for line in lines.split("\n") if line]
    return None


def extract_structured(
    content: str,
    title: Optional[str] = None,
    context: Optional[str] = None,
) -> dict:
    """Return ``{fields, confidence, notes}`` for a discovered document."""
    text = content or ""
    fields: dict = {}
    confidence: dict = {}
    notes: list[str] = []

    name = title or _first_sentence(text).split(".")[0][:120].strip()
    name = re.sub(r"^\s*[•\-•·]\s*", "", name).strip(" :\n")
    if name:
        fields["name"] = name
        confidence["name"] = 0.85 if title else 0.5

    type_result = _infer_type(text)
    if type_result:
        fields["type"], confidence["type"] = type_result
    elif context:
        lowered = context.lower()
        for keyword, opp_type in _TYPE_KEYWORDS:
            if keyword in lowered:
                fields["type"] = opp_type
                confidence["type"] = 0.5
                break
    if "type" not in fields:
        notes.append("Opportunity type could not be inferred.")

    provider = _extract_provider(context or text)
    if provider:
        fields["provider"] = provider
        confidence["provider"] = 0.7

    deadline = _clean_deadline(text)
    if deadline:
        fields["deadline"] = deadline
        confidence["deadline"] = 0.85

    benefit = _extract_benefit(text)
    if benefit:
        fields["benefit"], confidence["benefit"] = benefit

    income = _extract_income(text)
    if income:
        fields["income_limit"], confidence["income_limit"] = income

    percentage = _extract_percentage(text)
    if percentage:
        fields["minimum_percentage"], confidence["minimum_percentage"] = percentage

    age_min, age_max, age_conf = _extract_age(text)
    if age_conf:
        if age_min is not None:
            fields["age_min"] = age_min
            confidence["age_min"] = age_conf
        if age_max is not None:
            fields["age_max"] = age_max
            confidence["age_max"] = age_conf

    education = _extract_education_level(text)
    if education:
        fields["education_level"], confidence["education_level"] = education

    course = _extract_course(text)
    if course:
        fields["course"] = course
        confidence["course"] = 0.5

    state = _extract_state(text)
    if state:
        fields["state"] = state
        confidence["state"] = 0.85

    category = _extract_category(text)
    if category:
        fields["category"] = category
        confidence["category"] = 0.7

    gender = _extract_gender(text)
    if gender:
        fields["gender"] = gender
        confidence["gender"] = 0.7

    documents = _extract_documents(text)
    if documents:
        fields["documents"] = documents
        confidence["documents"] = 0.6

    description = _first_sentence(text)
    if description:
        fields["description"] = description
        confidence["description"] = 0.6

    return {"fields": fields, "confidence": confidence, "notes": notes}


def field_labels() -> tuple[str, ...]:
    """Opportunity fields the extractor can populate."""
    return (
        "name", "type", "provider", "description", "state", "district",
        "education_level", "course", "institution_type", "category", "gender",
        "income_limit", "minimum_percentage", "age_min", "age_max", "benefit",
        "documents", "deadline",
    )