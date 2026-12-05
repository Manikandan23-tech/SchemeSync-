"""Deterministic validation rules for discovered opportunities.

Produces a decision of ``validation_pending`` (safe to publish once approved),
``review_required`` (needs a human) or ``validation_failed`` (invalid), plus a
machine-readable ``errors`` dict keyed by field.
"""

from datetime import date
from typing import Optional

from app.models import OPPORTUNITY_TYPES
from app.discovery import constants
from app.discovery.extractor import field_labels

#: Fields a discovered opportunity must carry to be considered usable.
REQUIRED_FIELDS = ("name", "provider", "description")

#: Field -> coerce to numeric and validate before writing.
_NUMERIC_FIELDS = ("income_limit", "minimum_percentage", "age_min", "age_max")


def _coerce_number(value) -> Optional[float]:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.replace(",", "").replace("₹", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def validate_extraction(
    fields: dict,
    trust_level: int = 2,
    *,
    today: Optional[date] = None,
) -> dict:
    """Validate extracted fields and return ``{status, errors}``.

    Decisions:
      validation_pending - no problems; safe to publish once approved.
      review_required    - soft problems (missing core fields, past deadline,
                           low-trust source, missing type) need a human.
      validation_failed  - hard problems (invalid type/number, inverted ages,
                           unknown fields) must be corrected first.
    """
    errors: dict[str, list[str]] = {}
    hard = {"_hard": []}

    for required in REQUIRED_FIELDS:
        if not fields.get(required):
            errors.setdefault(required, []).append("Required field is missing.")

    unknown = set(fields) - set(field_labels())
    if unknown:
        hard["_hard"].append("Fields not recognised: " + ", ".join(sorted(unknown)))

    opp_type = fields.get("type")
    if opp_type is not None and opp_type not in OPPORTUNITY_TYPES:
        hard["_hard"].append(f"Type '{opp_type}' is not a supported opportunity type.")

    if "deadline" in fields:
        try:
            deadline = date.fromisoformat(str(fields["deadline"]))
            if deadline < (today or date.today()):
                errors.setdefault("deadline", []).append(
                    "Deadline is in the past; confirm the opportunity is still open."
                )
        except ValueError:
            hard["_hard"].append("Deadline is not a valid date.")

    for field in _NUMERIC_FIELDS:
        if field not in fields or fields[field] is None:
            continue
        value = _coerce_number(fields[field])
        if value is None:
            hard["_hard"].append(f"{field} is not numeric.")
            continue
        if field == "income_limit" and value <= 0:
            hard["_hard"].append("Income limit must be positive.")
        if field == "minimum_percentage" and value > 100:
            hard["_hard"].append("Percentage cannot exceed 100.")
        if field in ("age_min", "age_max") and not (0 <= value <= 120):
            hard["_hard"].append("Age must be between 0 and 120.")

    if (
        "age_min" in fields
        and "age_max" in fields
        and _coerce_number(fields["age_min"]) is not None
        and _coerce_number(fields["age_max"]) is not None
        and _coerce_number(fields["age_min"]) > _coerce_number(fields["age_max"])
    ):
        hard["_hard"].append("Age minimum exceeds age maximum.")

    if not hard["_hard"] and opp_type is None:
        errors.setdefault("type", []).append("Opportunity type is required.")

    if hard["_hard"]:
        errors["_hard"] = hard["_hard"]
        return {"status": constants.DISCOVERY_VALIDATION_FAILED, "errors": errors}

    if errors or trust_level <= 1:
        # Soft problems (or an untrusted source) require a human review.
        return {"status": constants.DISCOVERY_REVIEW_REQUIRED, "errors": errors}

    return {"status": constants.DISCOVERY_VALIDATION_PENDING, "errors": {}}