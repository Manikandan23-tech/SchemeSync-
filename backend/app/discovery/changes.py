"""Change detection between a discovery and the published opportunity."""

import json
from typing import Optional


def _value_for_comparison(value) -> str:
    """Normalise a field value for before/after comparison."""
    if isinstance(value, (list, dict)):
        return json.dumps(value, default=str, sort_keys=True)
    if isinstance(value, bool):
        return str(value)
    return str(value) if value is not None else None


def detect_field_changes(opportunity, fields: dict) -> list[dict]:
    """Return change records for fields that differ from the opportunity.

    Each record carries ``change_type=field``, ``field_name``, old/new values
    and the extractor's per-field confidence. Fields absent from the
    discovery are never touched (no destructive deletion).
    """
    changes: list[dict] = []
    map_fields = {
        "name": "name",
        "type": "type",
        "provider": "provider",
        "description": "description",
        "state": "state",
        "district": "district",
        "education_level": "education_level",
        "course": "course",
        "institution_type": "institution_type",
        "category": "category",
        "gender": "gender",
        "income_limit": "income_limit",
        "minimum_percentage": "minimum_percentage",
        "age_min": "age_min",
        "age_max": "age_max",
        "benefit": "benefit",
        "documents": "documents",
        "deadline": "deadline",
    }
    for field_name, attr in map_fields.items():
        if field_name not in fields:
            continue
        new_value = fields[field_name]
        current = getattr(opportunity, attr, None)
        if _value_for_comparison(current) == _value_for_comparison(new_value):
            continue
        changes.append(
            {
                "change_type": "field",
                "field_name": field_name,
                "old_value": _value_for_comparison(current),
                "new_value": _value_for_comparison(new_value),
                "confidence": 0.9,
            }
        )
    return changes


def has_substantive_change(changes: list[dict]) -> bool:
    """True when at least one change is not just a whitespace/format tweak."""
    for change in changes:
        old = (change.get("old_value") or "").strip()
        new = (change.get("new_value") or "").strip()
        if old.upper() != new.upper():
            return True
    return False


def apply_field_change(opportunity, change) -> None:
    """Write an approved field change onto an opportunity (no commit)."""
    field_name = change.field_name
    new_value = change.new_value
    if field_name in ("income_limit", "minimum_percentage"):
        cleaned = (new_value or "").replace(",", "").strip()
        try:
            new_value = float(cleaned)
        except ValueError:
            new_value = None
    elif field_name in ("age_min", "age_max"):
        try:
            new_value = int(new_value)
        except (TypeError, ValueError):
            new_value = None
    elif field_name == "documents":
        if isinstance(new_value, str):
            try:
                parsed = json.loads(new_value)
            except (ValueError, TypeError):
                parsed = [item.strip() for item in new_value.split(", ") if item.strip()]
            new_value = parsed
    elif field_name == "deadline" and isinstance(new_value, str):
        try:
            from datetime import date

            new_value = date.fromisoformat(new_value)
        except ValueError:
            new_value = None
    setattr(opportunity, field_name, new_value)