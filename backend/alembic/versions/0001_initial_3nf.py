"""Initial 18-table 3NF schema matching docs/design/04_database_schema.sql.

Revision ID: 0001_initial_3nf
Revises: None
Create Date: 2026-12-09
"""
from __future__ import annotations

from alembic import op

from app.db.base import Base
import app.models  # noqa: F401

revision = "0001_initial_3nf"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
