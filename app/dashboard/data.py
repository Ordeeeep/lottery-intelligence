"""Data access for the dashboard, with Streamlit caching.

The database URL is part of the cache key: switching ``LI_DATABASE_URL`` (for
example, from SQLite to PostgreSQL) must never return data cached from the other
database.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from lottery_intelligence.database.engine import Database
from lottery_intelligence.database.repositories import TicketRecord
from lottery_intelligence.statistics.frames import draw_frame

CACHE_TTL_SECONDS = 300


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
def load_frame(database_url: str, lottery: str) -> pd.DataFrame:
    """Every stored draw of a lottery, in the long-frame format."""
    database = Database.from_url(database_url)
    try:
        draws = database.repository().list_draws(lottery, newest_first=False)
    finally:
        database.dispose()
    return draw_frame(draws)


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def load_tickets(database_url: str, lottery: str, limit: int = 30) -> list[TicketRecord]:
    """Most recently generated tickets for a lottery."""
    database = Database.from_url(database_url)
    try:
        return database.repository().list_tickets(lottery, limit=limit)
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


__all__ = ["load_available", "load_frame", "load_tickets", "save_tickets"]


@st.cache_data(show_spinner=False)
def public_frame(slug: str) -> pd.DataFrame:
    """Cache only public results, never visitor tickets."""
    from scripts.public_history import public_history

    return draw_frame(public_history()[slug])
