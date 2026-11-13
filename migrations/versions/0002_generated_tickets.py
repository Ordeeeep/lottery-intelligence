"""Generated tickets, kept for later comparison with real draws.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-12

``numbers`` is a JSON array: a ticket is always read as a whole, never
aggregated by number in SQL, so a child table would add joins without value.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "generated_tickets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("lottery", sa.String(length=32), nullable=False),
        sa.Column("strategy", sa.String(length=32), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=True),
        sa.Column("numbers", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_generated_tickets")),
    )
    op.create_index(
        "ix_generated_tickets_lottery_created_at",
        "generated_tickets",
        ["lottery", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_generated_tickets_lottery_created_at", table_name="generated_tickets")
    op.drop_table("generated_tickets")
