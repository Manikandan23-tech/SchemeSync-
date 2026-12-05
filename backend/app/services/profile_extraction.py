"""Deterministic profile extraction from free-form user messages.

Only information explicitly stated by the user is extracted. Nothing is ever
inferred (no genders/categories/incomes guessed from universities or names).
Values are validated and normalised before being returned.
"""

import re
from typing import Optional

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_AGE_RE = re.compile(
    r"\b(?:age\s*(?:is|of|:)?\s*)?(1[0-9]|2[0-5])\s*(?:years?|yrs?|year old|yr old)?\s*(?:old)?\b",
    re.I,
)
_AGE_I_AM_RE = re.compile(r"\bi\s+(?:am|'m)\s+(?:only\s+)?(1[0-9]|2[0-9])\b", re.I)

_DEGREE_RE = re.compile(
    r"\b(M\.?Sc\.?|MBA|MCA|M\.?Tech\.?|M\.?Com\.?|M\.?A\.?|M\.?E\.?|MMS|"
    r"B\.?Sc\.?|BTech|B\.?Tech\.?|B\.?Com\.?|B\.?A\.?|B\.?E\.?|BCA|BBA|"
    r"PhD|Ph\.?D\.?|Diploma|ITI|Integrated)\b",
    re.I,
)

_DEGREE_LEVEL = {
    "msc": "Postgraduate", "m.sc": "Postgraduate", "mba": "Postgraduate",
    "mca": "Postgraduate", "m.tech": "Postgraduate", "mtech": "Postgraduate",
    "m.com": "Postgraduate", "mcom": "Postgraduate", "ma": "Postgraduate",
    "m.a": "Postgraduate", "me": "Postgraduate", "m.e": "Postgraduate",
    "mms": "Postgraduate",
    "bsc": "Undergraduate", "b.sc": "Undergraduate", "btech": "Undergraduate",
    "b.tech": "Undergraduate", "b.com": "Undergraduate", "bcom": "Undergraduate",
    "ba": "Undergraduate", "b.a": "Undergraduate", "be": "Undergraduate",
    "b.e": "Undergraduate", "bca": "Undergraduate", "bba": "Undergraduate",
    "phd": "Doctoral", "ph.d": "Doctoral", "diploma": "Diploma",
    "iti": "ITI", "integrated": "Integrated",
}

#: Literal wording used by the guided-chat education-level options.
_EDU_LEVEL_RE = re.compile(
    r"\b(post[-\s]?graduate|undergraduate|higher secondary|secondary|"
    r"doctoral|ph\.?d[-\s]?student|diploma|iti)\b",
    re.I,
)
_EDU_LEVEL_MAP = {
    "postgraduate": "Postgraduate", "post-graduate": "Postgraduate",
    "undergraduate": "Undergraduate",
    "higher secondary": "Secondary", "secondary": "Secondary",
    "doctoral": "Doctoral", "phd": "Doctoral", "ph.d": "Doctoral",
    "phd student": "Doctoral", "ph.d student": "Doctoral",
    "diploma": "Diploma", "iti": "ITI",
}

#: Tokens that terminate a course phrase.
_COURSE_BOUNDARY = {
    "in", "at", "from", "and", "with", "for", "during", "my", "the", "i",
    "i'm", "i", "am", "so", "but", "while", "after", "before", "scored",
    "income", "percentage", "marks", "age", "years", "year", "old", "be",
    "is", "are", "belong", "belonging", "from", "tamil", "kerala", "andhra",
    "karnataka", "mumbai", "delhi", "kolkata", "bengaluru", "chennai",
    "studying", "doing", "pursuing", "institute", "college", "university",
    "class", "semester", "to", "of", "would", "will", "need", "want",
}

_INCOME_CONTEXT_RE = re.compile(r"\b(?:income|lakh|lakhs|rupees|rs\.?|earn|earning|salary)\b|₹", re.I)
_INCOME_LAKH_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:lakhs?|lakh)", re.I)
_INCOME_THOUSAND_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:thousands?|k)\b", re.I)
_INCOME_PLAIN_RE = re.compile(r"\b(?:income|family income|annual income|salary)\b[^\d.\n]{0,20}(\d{4,7})\b", re.I)
# Income expressed as a range ("₹2–3L", "2-3 lakh") -> midpoint, or as an
# open bound ("Below ₹1L", "Above ₹5L"). These match the guided-chat options.
_INCOME_RANGE_RE = re.compile(
    r"\b(?:between\s+)?(?:below|less than|under|above|more than)?\s*₹?\s*"
    r"(\d+(?:\.\d+)?)\s*(?:[-–—]|to|and)\s*₹?\s*(\d+(?:\.\d+)?)\s*(?:lakhs?|L)\b",
    re.I,
)
_INCOME_BOUND_RE = re.compile(
    r"\b(below|less than|under|above|more than)\s*₹?\s*(\d+(?:\.\d+)?)\s*(?:lakhs?|L)\b",
    re.I,
)

_PERCENT_RE = re.compile(
    r"(\d{1,3}(?:\.\d+)?)\s*(?:%|percent|per cent)|"
    r"\b(?:scored|my percentage is|percentage is|percentage of|marks)\s*(?:is\s*)?(\d{1,3}(?:\.\d+)?)",
    re.I,
)

_GENDER_RE = re.compile(r"\b(female|girl|woman|women|male|boy|man|men)\b", re.I)
_GENDER_MAP = {
    "female": "Female", "girl": "Female", "woman": "Female", "women": "Female",
    "male": "Male", "boy": "Male", "man": "Male", "men": "Male",
}

_STATE_MAP = {
    "tamil nadu": "Tamil Nadu", "tn": "Tamil Nadu",
    "andhra pradesh": "Andhra Pradesh", "andhra": "Andhra Pradesh", "ap": "Andhra Pradesh",
    "karnataka": "Karnataka", "ker": "Karnataka", "bangalore": "Karnataka",
    "kerala": "Kerala",
    "karnataka": "Karnataka",
    "maharashtra": "Maharashtra", "mumbai": "Maharashtra", "pune": "Maharashtra",
    "delhi": "Delhi", "new delhi": "Delhi", "nct of delhi": "Delhi",
    "west bengal": "West Bengal", "kolkata": "West Bengal",
    "uttar pradesh": "Uttar Pradesh", "up": "Uttar Pradesh",
    "gujarat": "Gujarat",
    "rajasthan": "Rajasthan",
    "madhya pradesh": "Madhya Pradesh", "mp": "Madhya Pradesh",
    "bihar": "Bihar",
    "odisha": "Odisha", "orissa": "Odisha",
    "assam": "Assam", "telangana": "Telangana", "hyderabad": "Telangana",
    "punjab": "Punjab", "haryana": "Haryana", "chandigarh": "Chandigarh",
    "jharkhand": "Jharkhand", "chhattisgarh": "Chhattisgarh",
    "goa": "Goa", "himachal pradesh": "Himachal Pradesh",
    "uttarakhand": "Uttarakhand", "jammu and kashmir": "Jammu and Kashmir",
    "j&k": "Jammu and Kashmir",
}

_CATEGORY_RE = re.compile(
    r"\b(scheduled caste|scheduled tribe|other backward class|backward class|"
    r"most backward|sc/|st/|oc|general|minority|obc|mbc|dnc|sc\b|st\b|bc\b)\b",
    re.I,
)
_CATEGORY_MAP = {
    "sc": "SC", "scheduled caste": "SC", "sc/": "SC",
    "st": "ST", "scheduled tribe": "ST", "st/": "ST",
    "obc": "OBC", "other backward class": "OBC",
    "bc": "BC", "backward class": "BC",
    "mbc": "MBC", "most backward": "MBC",
    "dnc": "DNC",
    "general": "General", "oc": "General", "open": "General",
    "minority": "Minority",
}

#: A reply that is only a category token (e.g. the guided-chat option "OBC").
_CATEGORY_EXACT_RE = re.compile(
    r"^\s*(?:i (?:am|'m)\s+)?(scheduled caste|scheduled tribe|other backward "
    r"class|most backward|backward class|obc|mbc|dnc|sc|st|bc|general|minority|open)"
    r"\s*[,.]?\s*$",
    re.I,
)

_INSTITUTION_RE = re.compile(
    r"\b(government-aided|private|government|govt|aided|unaided)\s*(college|institution|university|colleges)?\b",
    re.I,
)
_INSTITUTION_MAP = {
    "private": "Private", "unaided": "Private", "self financing": "Private",
    "government": "Government", "govt": "Government",
    "aided": "Government-aided", "government-aided": "Government-aided",
}

_RURAL_URBAN_RE = re.compile(r"\b(rural|urban|village|city)\b", re.I)
_DISABILITY_RE = re.compile(r"\b(disab|pwd|physically challenged|special needs|blindness)\b", re.I)


def _clean_integer(value: str) -> Optional[int]:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _clean_float(value: str) -> Optional[float]:
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


def extract_profile(message: str) -> dict:
    """Return a dict of validated profile updates stated in ``message``."""
    updates: dict = {}
    text = message.strip()

    # --- Age -----------------------------------------------------------------
    age_match = _AGE_RE.search(text) or _AGE_I_AM_RE.search(text)
    if age_match:
        age = _clean_integer(age_match.group(1))
        if age and 0 <= age <= 120:
            updates["age"] = age

    # --- Gender ----------------------------------------------------------------
    gender_match = _GENDER_RE.search(text)
    if gender_match:
        updates["gender"] = _GENDER_MAP[gender_match.group(1).lower()]

    # --- State ------------------------------------------------------------------
    lowered = text.lower()
    for alias, state in sorted(_STATE_MAP.items(), key=lambda kv: len(kv[0]), reverse=True):
        if re.search(rf"\b{re.escape(alias)}\b", lowered):
            updates["state"] = state
            break

    # --- Category ---------------------------------------------------------------
    # Only trust explicit "belong to / category / I am" phrases to reduce false
    # positives from the standalone two-letter codes.
    category_match = _CATEGORY_RE.search(text)
    if category_match:
        key = category_match.group(1).lower()
        if key in _CATEGORY_MAP and re.search(
            r"\b(belong|category|caste|community|i am|i'm)\b", text, re.I
        ):
            updates["category"] = _CATEGORY_MAP[key]
    if "category" not in updates:
        exact = _CATEGORY_EXACT_RE.search(text)
        if exact:
            updates["category"] = _CATEGORY_MAP.get(exact.group(1).lower())

    # --- Education level + course -------------------------------------------------
    degree_match = _DEGREE_RE.search(text)
    if degree_match:
        degree = degree_match.group(0).strip().lower()
        updates["education_level"] = _DEGREE_LEVEL.get(degree)
        course = _extract_course(text, degree_match)
        if course:
            updates["course"] = course
    if "education_level" not in updates:
        edu_match = _EDU_LEVEL_RE.search(text)
        if edu_match:
            updates["education_level"] = _EDU_LEVEL_MAP.get(edu_match.group(1).lower())

    # --- Institution type ---------------------------------------------------------
    inst_match = _INSTITUTION_RE.search(text)
    if inst_match:
        key = inst_match.group(1).lower()
        updates["institution_type"] = _INSTITUTION_MAP.get(key)

    # --- Rural / urban -------------------------------------------------------------
    area_match = _RURAL_URBAN_RE.search(text)
    if area_match:
        area = area_match.group(1).lower()
        updates["rural_urban"] = "Rural" if area in ("rural", "village") else "Urban"

    # --- Disability ----------------------------------------------------------------
    if _DISABILITY_RE.search(text):
        updates["disability_status"] = "Yes"

    # --- Annual income ---------------------------------------------------------------
    if _INCOME_CONTEXT_RE.search(text):
        range_match = _INCOME_RANGE_RE.search(text)
        bound_match = _INCOME_BOUND_RE.search(text)
        lakh = _INCOME_LAKH_RE.search(text)
        thousand = _INCOME_THOUSAND_RE.search(text)
        plain = _INCOME_PLAIN_RE.search(text)
        if range_match:
            low = _clean_float(range_match.group(1))
            high = _clean_float(range_match.group(2))
            if low is not None and high is not None:
                updates["annual_income"] = int(((low + high) / 2) * 100000)
        elif bound_match:
            value = _clean_float(bound_match.group(2))
            if value is not None:
                updates["annual_income"] = int(value * 100000)
        elif lakh:
            value = _clean_float(lakh.group(1))
            if value is not None:
                updates["annual_income"] = int(value * 100000)
        elif thousand:
            value = _clean_float(thousand.group(1))
            if value is not None:
                updates["annual_income"] = int(value * 1000)
        elif plain:
            value = _clean_integer(plain.group(1))
            if value is not None:
                updates["annual_income"] = value

    # --- Percentage -------------------------------------------------------------------
    percent_match = _PERCENT_RE.search(text)
    if percent_match:
        raw = percent_match.group(1) or percent_match.group(2)
        value = _clean_float(raw)
        if value is not None and 0 <= value <= 100:
            updates["percentage"] = value

    return updates


def _extract_course(text: str, degree_match) -> Optional[str]:
    """Extract the course phrase that follows a detected degree token."""
    start = degree_match.start()
    tokens = re.split(r"\s+", text[start:])
    collected: list[str] = []
    for token in tokens:
        token_clean = token.strip(".,;:!?")
        cleaned = token_clean.lower()
        if not token_clean:
            continue
        if cleaned in _COURSE_BOUNDARY or re.match(r"^\d+", token_clean):
            break
        if len(collected) >= 8:
            break
        collected.append(token_clean)
    if not collected:
        return None
    course = " ".join(collected).strip()
    # Drop a lone degree token with no actual subject (e.g. just "MSc").
    if course.lower() == degree_match.group(0).lower():
        return course
    return course or None