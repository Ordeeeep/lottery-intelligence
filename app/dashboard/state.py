"""Session state and query-parameter synchronization for the dashboard."""

from __future__ import annotations

from dataclasses import dataclass

import streamlit as st

from app.dashboard.styles.tokens import ThemeMode

WINDOWS: dict[str, int | None] = {
    "100 últimos": 100,
    "500 últimos": 500,
    "1.000 últimos": 1000,
    "Tudo": None,
}

DEFAULT_THEME: ThemeMode = "dark"
DEFAULT_PAGE = "Visão geral"
DEFAULT_WINDOW = "Tudo"
DEFAULT_ROWS_PER_PAGE = 15


@dataclass(frozen=True)
class NavItem:
    """Single sidebar navigation entry pointing to a real implemented view."""

    group: str
    page: str
    label: str
    icon: str
    subtitle: str


NAV_ITEMS: tuple[NavItem, ...] = (
    NavItem(
        "Visão geral",
        "Visão geral",
        "Dashboard",
        ":material/dashboard:",
        "Panorama do histórico e últimos concursos",
    ),
    NavItem(
        "Análises",
        "Frequência",
        "Frequência",
        ":material/bar_chart:",
        "Frequência observada, esperada e desvios",
    ),
    NavItem(
        "Análises",
        "Atrasos",
        "Atrasos",
        ":material/schedule:",
        "Tempo em sorteios desde a última aparição",
    ),
    NavItem(
        "Análises",
        "Distribuições",
        "Distribuições",
        ":material/analytics:",
        "Paridade, faixas, somas, sequências e correlações",
    ),
    NavItem(
        "Análises",
        "Períodos",
        "Períodos",
        ":material/compare_arrows:",
        "Comparação histórica antes e depois de um corte",
    ),
    NavItem(
        "Ferramentas",
        "Gerar jogos",
        "Gerador e conferência",
        ":material/tune:",
        "Estratégias, filtros, comparação e histórico",
    ),
    NavItem(
        "Laboratório",
        "Machine Learning",
        "Machine Learning",
        ":material/science:",
        "Backtesting walk-forward contra o baseline aleatório",
    ),
    NavItem(
        "Sistema",
        "Base de dados",
        "Base de dados",
        ":material/database:",
        "Integridade do acervo, lacunas e catálogo",
    ),
    NavItem(
        "Sistema",
        "Configurações",
        "Configurações",
        ":material/settings:",
        "Aparência, preferências, cache e sistema",
    ),
)

PAGE_NAMES: tuple[str, ...] = tuple(item.page for item in NAV_ITEMS)
NAV_BY_PAGE: dict[str, NavItem] = {item.page: item for item in NAV_ITEMS}


def query_param(key: str) -> str | None:
    """Read a string query parameter, or ``None`` when absent/empty."""
    value = st.query_params.get(key)
    return value if isinstance(value, str) and value else None


def init_preferences() -> None:
    """Initialize persistent UI preferences in ``session_state`` once."""
    if "li_theme" not in st.session_state:
        qp_theme = query_param("theme")
        st.session_state["li_theme"] = qp_theme if qp_theme in ("dark", "light") else DEFAULT_THEME

    if "li_page" not in st.session_state:
        qp_page = query_param("page")
        st.session_state["li_page"] = qp_page if qp_page in NAV_BY_PAGE else DEFAULT_PAGE

    if "li_window" not in st.session_state:
        qp_window = query_param("window")
        st.session_state["li_window"] = qp_window if qp_window in WINDOWS else DEFAULT_WINDOW

    if "li_rows_per_page" not in st.session_state:
        st.session_state["li_rows_per_page"] = DEFAULT_ROWS_PER_PAGE


def get_theme() -> ThemeMode:
    value = st.session_state.get("li_theme", DEFAULT_THEME)
    return "light" if value == "light" else "dark"


def set_theme(mode: ThemeMode) -> None:
    st.session_state["li_theme"] = mode


def get_page() -> str:
    value = st.session_state.get("li_page", DEFAULT_PAGE)
    return str(value) if value in NAV_BY_PAGE else DEFAULT_PAGE


def set_page(page: str) -> None:
    if page in NAV_BY_PAGE:
        st.session_state["li_page"] = page


def get_window_label() -> str:
    value = st.session_state.get("li_window", DEFAULT_WINDOW)
    return str(value) if value in WINDOWS else DEFAULT_WINDOW


def set_window_label(label: str) -> None:
    if label in WINDOWS:
        st.session_state["li_window"] = label


def get_rows_per_page() -> int:
    value = int(st.session_state.get("li_rows_per_page", DEFAULT_ROWS_PER_PAGE))
    return max(5, min(value, 100))


def set_rows_per_page(rows: int) -> None:
    st.session_state["li_rows_per_page"] = max(5, min(int(rows), 100))


def sync_query_params(*, lottery: str | None, window: str, page: str, theme: ThemeMode) -> None:
    """Keep shareable URL parameters in sync with current selections."""
    wanted: dict[str, str] = {"page": page, "window": window, "theme": theme}
    if lottery:
        wanted["lottery"] = lottery
    for key, value in wanted.items():
        if st.query_params.get(key) != value:
            st.query_params[key] = value


__all__ = [
    "DEFAULT_PAGE",
    "DEFAULT_ROWS_PER_PAGE",
    "DEFAULT_THEME",
    "DEFAULT_WINDOW",
    "NAV_BY_PAGE",
    "NAV_ITEMS",
    "PAGE_NAMES",
    "WINDOWS",
    "NavItem",
    "get_page",
    "get_rows_per_page",
    "get_theme",
    "get_window_label",
    "init_preferences",
    "query_param",
    "set_page",
    "set_rows_per_page",
    "set_theme",
    "set_window_label",
    "sync_query_params",
]
