
"""Import opportunities from data/opportunities.csv into PostgreSQL.

Run from the backend directory:

    python -m scripts.seed_opportunities
"""

import csv
import json
import sys
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.database import SessionLocal
from app.models import OPPORTUNITY_TYPES, Opportunity


OPPORTUNITIES_CSV = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "opportunities.csv"
)

REQUIRED_FIELDS = ("name", "type", "provider", "description")


def _parse(value: str) -> str | None:
    """Convert a CSV string to None or a trimmed, non-empty string."""
    if value is None:
        return None

    stripped = value.strip()
    return stripped if stripped else None


def _parse_numeric(value: str) -> float | None:
    parsed = _parse(value)

    if parsed is None:
        return None

    try:
        return float(parsed)
    except ValueError as exc:
        raise ValueError(f"invalid numeric value: {value!r}") from exc


def _parse_int(value: str) -> int | None:
    parsed = _parse(value)

    if parsed is None:
        return None

    try:
        return int(parsed)
    except ValueError as exc:
        raise ValueError(f"invalid integer value: {value!r}") from exc


def _parse_date(value: str) -> date | None:
    """Accept both ISO and DD-MM-YYYY date formats."""
    parsed = _parse(value)

    if parsed is None:
        return None

    for date_format in ("%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(parsed, date_format).date()
        except ValueError:
            continue

    raise ValueError(f"invalid date value: {value!r}")


def _parse_bool(value: str) -> bool:
    parsed = _parse(value)

    if parsed is None:
        return True

    return parsed.lower() in ("true", "1", "yes")


def _parse_documents(value: str) -> list[str] | None:
    parsed = _parse(value)

    if parsed is None:
        return None

    try:
        items = json.loads(parsed)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"invalid JSON in documents: {value!r}"
        ) from exc

    if not isinstance(items, list):
        raise ValueError("documents must be a JSON list")

    return [
        str(item).strip()
        for item in items
        if str(item).strip()
    ]


def load_csv_rows() -> list[dict]:
    """Read the CSV and return validated opportunity dictionaries."""

    if not OPPORTUNITIES_CSV.exists():
        sys.exit(f"CSV not found: {OPPORTUNITIES_CSV}")

    rows: list[dict] = []

    with OPPORTUNITIES_CSV.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        for line_no, raw in enumerate(reader, start=2):
            try:
                rows.append(_row_to_dict(raw))

            except ValueError as exc:
                print(
                    f"  Invalid record at line {line_no}: {exc}"
                )

    return rows


def _row_to_dict(raw: dict) -> dict:
    """Convert one CSV row into an Opportunity dictionary."""

    missing = [
        field
        for field in REQUIRED_FIELDS
        if not _parse(raw.get(field))
    ]

    if missing:
        raise ValueError(
            f"missing required field(s): {', '.join(missing)}"
        )

    opp_type = _parse(raw.get("type"))
    assert opp_type is not None

    if opp_type not in OPPORTUNITY_TYPES:
        raise ValueError(f"unknown type: {opp_type!r}")

    return {
        "name": str(_parse(raw.get("name"))),
        "type": opp_type,
        "provider": str(_parse(raw.get("provider"))),
        "description": str(_parse(raw.get("description"))),

        "state": _parse(raw.get("state")),
        "district": _parse(raw.get("district")),
        "education_level": _parse(raw.get("education_level")),
        "course": _parse(raw.get("course")),
        "institution_type": _parse(raw.get("institution_type")),
        "category": _parse(raw.get("category")),
        "gender": _parse(raw.get("gender")),

        "income_limit": _parse_numeric(raw.get("income_limit")),
        "minimum_percentage": _parse_numeric(
            raw.get("minimum_percentage")
        ),
        "age_min": _parse_int(raw.get("age_min")),
        "age_max": _parse_int(raw.get("age_max")),

        "benefit": _parse(raw.get("benefit")),
        "documents": _parse_documents(raw.get("documents")),

        "application_url": _parse(raw.get("application_url")),
        "official_source": _parse(raw.get("official_source")),
        "source_url": _parse(raw.get("source_url")),

        "deadline": _parse_date(raw.get("deadline")),
        "last_verified": _parse_date(raw.get("last_verified")),

        "status": _parse_bool(raw.get("status")),
    }


def seed_opportunities() -> None:
    """Insert validated opportunities without duplicating existing names."""

    print(f"Loading opportunities from {OPPORTUNITIES_CSV}...")

    rows = load_csv_rows()

    if not rows:
        sys.exit(
            "No valid records found. Database was not modified."
        )

    db: Session = SessionLocal()

    try:
        inserted = 0
        skipped = 0

        for data in rows:
            exists = db.scalar(
                select(func.count())
                .select_from(Opportunity)
                .where(Opportunity.name == data["name"])
            )

            if exists:
                skipped += 1
                continue

            db.add(models.Opportunity(**data))
            inserted += 1

        db.commit()

        print("\nImport Summary")
        print("------------------------------")
        print(f"Valid records: {len(rows)}")
        print(f"Inserted: {inserted}")
        print(f"Skipped (already present): {skipped}")
        print("Completed successfully.")

    except Exception as exc:
        db.rollback()
        sys.exit(f"Seed failed: {exc}")

    finally:
        db.close()


if __name__ == "__main__":
    seed_opportunities()
