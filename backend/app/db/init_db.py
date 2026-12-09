"""
One-command database initializer (creates tables & populates synthetic demo data).
Run from backend/: python -m app.db.init_db
"""
from __future__ import annotations

from app.db.base import Base, get_engine, get_session_factory
from app.db.seed import seed_demo_data
import app.models  # noqa: F401


def main() -> None:
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    db = get_session_factory()()
    try:
        summary = seed_demo_data(db)
        print("Database initialized & demo seed ready:", summary)
    finally:
        db.close()


if __name__ == "__main__":
    main()
