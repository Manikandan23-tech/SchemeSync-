"""Create database tables without destroying existing data.

Run from the backend directory:

    python app/init_db.py
"""

from app.database import Base, engine
from app import models  # noqa: F401  (registers models with Base.metadata)


def init_db() -> None:
    print("Creating missing database tables...")
    Base.metadata.create_all(bind=engine)
    existing = Base.metadata.tables.keys()
    print(f"Tables ensured: {', '.join(sorted(existing))}")
    print("Done.")


if __name__ == "__main__":
    init_db()