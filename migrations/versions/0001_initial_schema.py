"""Initial schema: draws, numbers, extras, sources and ingestion runs.

Revision ID: 0001
Revises:
Create Date: 2026-11-12

Generated with ``alembic revision --autogenerate`` from
``lottery_intelligence.database.tables`` and then reviewed: constraint names
follow the project's naming convention, and the unique key on
``(lottery, contest, draw_index)`` is what makes ingestion idempotent.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sources",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sources")),
        sa.UniqueConstraint("name", name=op.f("uq_sources_name")),
    )

    op.create_table(
        "draws",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("lottery", sa.String(length=32), nullable=False),
        sa.Column("contest", sa.Integer(), nullable=False),
        sa.Column("draw_index", sa.Integer(), nullable=False),
        sa.Column("draw_date", sa.Date(), nullable=False),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("payload_hash", sa.String(length=64), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["sources.id"],
            name=op.f("fk_draws_source_id_sources"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_draws")),
        sa.UniqueConstraint("lottery", "contest", "draw_index", name="uq_draws_identity"),
    )
    op.create_index("ix_draws_lottery_contest", "draws", ["lottery", "contest"], unique=False)
    op.create_index("ix_draws_lottery_draw_date", "draws", ["lottery", "draw_date"], unique=False)
    op.create_index(op.f("ix_draws_source_id"), "draws", ["source_id"], unique=False)

    op.create_table(
        "draw_numbers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("draw_id", sa.Integer(), nullable=False),
        sa.Column("lottery", sa.String(length=32), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["draw_id"],
            ["draws.id"],
            name=op.f("fk_draw_numbers_draw_id_draws"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_draw_numbers")),
        sa.UniqueConstraint("draw_id", "position", name="uq_draw_numbers_position"),
    )
    op.create_index(op.f("ix_draw_numbers_draw_id"), "draw_numbers", ["draw_id"], unique=False)
    op.create_index(
        "ix_draw_numbers_lottery_value", "draw_numbers", ["lottery", "value"], unique=False
    )

    op.create_table(
        "draw_extras",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("draw_id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=32), nullable=False),
        sa.Column("value", sa.String(length=128), nullable=False),
        sa.ForeignKeyConstraint(
            ["draw_id"], ["draws.id"], name=op.f("fk_draw_extras_draw_id_draws"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_draw_extras")),
        sa.UniqueConstraint("draw_id", "key", name="uq_draw_extras_key"),
    )
    op.create_index(op.f("ix_draw_extras_draw_id"), "draw_extras", ["draw_id"], unique=False)

    op.create_table(
        "ingestion_runs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("lottery", sa.String(length=32), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fetched", sa.Integer(), nullable=False),
        sa.Column("written", sa.Integer(), nullable=False),
        sa.Column("skipped", sa.Integer(), nullable=False),
        sa.Column("failed", sa.Integer(), nullable=False),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("app_version", sa.String(length=16), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ingestion_runs")),
    )
    op.create_index(
        "ix_ingestion_runs_lottery_started_at",
        "ingestion_runs",
        ["lottery", "started_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_ingestion_runs_lottery_started_at", table_name="ingestion_runs")
    op.drop_table("ingestion_runs")
    op.drop_index(op.f("ix_draw_extras_draw_id"), table_name="draw_extras")
    op.drop_table("draw_extras")
    op.drop_index("ix_draw_numbers_lottery_value", table_name="draw_numbers")
    op.drop_index(op.f("ix_draw_numbers_draw_id"), table_name="draw_numbers")
    op.drop_table("draw_numbers")
    op.drop_index(op.f("ix_draws_source_id"), table_name="draws")
    op.drop_index("ix_draws_lottery_draw_date", table_name="draws")
    op.drop_index("ix_draws_lottery_contest", table_name="draws")
    op.drop_table("draws")
    op.drop_table("sources")
