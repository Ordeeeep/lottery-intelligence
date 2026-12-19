"""Data access for the dashboard, with Streamlit caching.

The database URL is part of the cache key: switching ``LI_DATABASE_URL`` (for
example, from SQLite to PostgreSQL) must never return data cached from the other
database.
"""

from __future__ import annotations

from datetime import UTC, datetime
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from sqlalchemy import func, select

from lottery_intelligence.database.engine import Database
from lottery_intelligence.database.repositories import LotteryStats, TicketRecord
from lottery_intelligence.database.tables import DrawRow, IngestionRunRow
from lottery_intelligence.statistics.frames import draw_frame

CACHE_TTL_SECONDS = 300
BR_TZ = ZoneInfo("America/Sao_Paulo")


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def load_available(database_url: str) -> list[tuple[str, int]]:
    """Lotteries that actually have data, with their draw counts."""
    database = Database.from_url(database_url)
    try:
        stats = database.repository().stats()
    finally:
        database.dispose()
    return [(item.lottery, item.draws) for item in stats]


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def load_db_stats(database_url: str) -> list[LotteryStats]:
    """Full aggregate stats per lottery currently stored in the database."""
    database = Database.from_url(database_url)
    try:
        return database.repository().stats()
    finally:
        database.dispose()


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def load_frame(database_url: str, lottery: str) -> pd.DataFrame:
    """Every stored draw of a lottery, in the long-frame format."""
    database = Database.from_url(database_url)
    try:
        draws = database.repository().list_draws(lottery, newest_first=False)
    finally:
        database.dispose()
    return draw_frame(draws)


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def load_tickets(database_url: str, lottery: str, limit: int = 50) -> list[TicketRecord]:
    """Most recently generated tickets for a lottery."""
    database = Database.from_url(database_url)
    try:
        return database.repository().list_tickets(lottery, limit=limit)
    finally:
        database.dispose()


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def load_missing_contests(database_url: str, lottery: str) -> list[int]:
    """Missing contest numbers between contest 1 and the latest stored contest."""
    database = Database.from_url(database_url)
    try:
        return database.repository().missing_contests(lottery)
    finally:
        database.dispose()


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def load_last_collected_at(database_url: str, lottery: str) -> datetime | None:
    """Timestamp of the most recently collected draw for a lottery."""
    database = Database.from_url(database_url)
    try:
        session = database.session_factory()
        try:
            return session.execute(
                select(func.max(DrawRow.collected_at)).where(DrawRow.lottery == lottery)
            ).scalar_one_or_none()
        finally:
            session.close()
    finally:
        database.dispose()


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def load_ingestion_runs(database_url: str, limit: int = 20) -> pd.DataFrame:
    """Audit log of recent ingestion runs, if any exist."""
    columns = [
        "Modalidade",
        "Modo",
        "Status",
        "Início",
        "Buscados",
        "Gravados",
        "Ignorados",
        "Falhas",
        "Versão",
    ]
    database = Database.from_url(database_url)
    try:
        session = database.session_factory()
        try:
            rows = (
                session.execute(
                    select(IngestionRunRow).order_by(IngestionRunRow.id.desc()).limit(limit)
                )
                .scalars()
                .all()
            )
            if not rows:
                return pd.DataFrame(columns=columns)
            records = [
                {
                    "Modalidade": row.lottery,
                    "Modo": row.mode,
                    "Status": row.status,
                    "Início": format_br_datetime(row.started_at),
                    "Buscados": int(row.fetched),
                    "Gravados": int(row.written),
                    "Ignorados": int(row.skipped),
                    "Falhas": int(row.failed),
                    "Versão": row.app_version or "—",
                }
                for row in rows
            ]
            return pd.DataFrame(records, columns=columns)
        finally:
            session.close()
    finally:
        database.dispose()


def save_tickets(database_url: str, tickets: list[TicketRecord]) -> int:
    """Persist generated tickets and invalidate the cached list."""
    database = Database.from_url(database_url)
    try:
        saved = database.repository().save_tickets(tickets)
    finally:
        database.dispose()
    load_tickets.clear()
    return saved


def clear_all_caches() -> None:
    """Invalidate every dashboard data cache."""
    load_available.clear()
    load_db_stats.clear()
    load_frame.clear()
    load_tickets.clear()
    load_missing_contests.clear()
    load_last_collected_at.clear()
    load_ingestion_runs.clear()


def database_engine_label(database_url: str) -> str:
    """Safe, credential-free label describing the active database backend."""
    parsed = urlparse(database_url)
    scheme = parsed.scheme.split("+", maxsplit=1)[0].lower()
    if scheme == "sqlite":
        filename = parsed.path.rsplit("/", maxsplit=1)[-1] or "memory"
        return f"SQLite ({filename})"
    if scheme in {"postgresql", "postgres"}:
        host = parsed.hostname or "localhost"
        db_name = parsed.path.lstrip("/") or "lottery"
        return f"PostgreSQL ({host}/{db_name})"
    return scheme.upper() or "Database"


def format_br_int(value: int | float) -> str:
    """Format integers using Brazilian thousands separator (dot)."""
    return f"{round(value):,}".replace(",", ".")


def format_br_float(value: float, decimals: int = 2) -> str:
    """Format floats using Brazilian decimal comma and dot thousands."""
    raw = f"{value:,.{decimals}f}"
    return raw.replace(",", "_").replace(".", ",").replace("_", ".")


def format_br_datetime(dt: datetime | None) -> str:
    """Format a datetime in DD/MM/AAAA HH:MM (America/Sao_Paulo)."""
    if dt is None:
        return "—"
    localized = (dt if dt.tzinfo else dt.replace(tzinfo=UTC)).astimezone(BR_TZ)
    return localized.strftime("%d/%m/%Y %H:%M")


__all__ = [
    "BR_TZ",
    "CACHE_TTL_SECONDS",
    "clear_all_caches",
    "database_engine_label",
    "format_br_datetime",
    "format_br_float",
    "format_br_int",
    "load_available",
    "load_db_stats",
    "load_frame",
    "load_ingestion_runs",
    "load_last_collected_at",
    "load_missing_contests",
    "load_tickets",
    "save_tickets",
]
