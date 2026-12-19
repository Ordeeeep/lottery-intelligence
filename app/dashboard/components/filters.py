"""Reusable filter controls."""

from __future__ import annotations

import streamlit as st

from app.dashboard.state import WINDOWS, get_window_label, set_window_label


def window_selector(*, key: str = "li_header_window") -> str:
    """Compact analysis-window selector synchronized with session state."""
    options = list(WINDOWS)
    current = get_window_label()
    index = options.index(current) if current in options else 0
    selected = st.selectbox(
        "Janela",
        options,
        index=index,
        key=key,
        label_visibility="collapsed",
        help="Define quantos concursos mais recentes entram no cálculo estatístico.",
    )
    if selected != current:
        set_window_label(selected)
    return str(selected)


__all__ = ["window_selector"]
