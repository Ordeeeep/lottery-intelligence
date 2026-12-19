"""Top application bar: breadcrumb, page title, modality pill and DB status."""

from __future__ import annotations

import html

import streamlit as st

from app.dashboard.data import format_br_datetime
from app.dashboard.styles.tokens import ThemeMode, modality_accent
from lottery_intelligence.domain.spec import LotterySpec


def render_topbar(
    *,
    group: str,
    title: str,
    spec: LotterySpec | None,
    window_label: str,
    last_collected_at: object = None,
    db_ok: bool = True,
    db_label: str = "Conectado",
    theme: ThemeMode = "dark",
) -> None:
    """Render the concise, high-density top header."""
    pills: list[str] = []
    page_title = spec.name if spec and title == "Dashboard" else title
    period = "Histórico completo" if window_label == "Tudo" else window_label

    if spec is not None and title != "Dashboard":
        dot_color = modality_accent(spec.slug, theme)
        pills.append(
            f'<span class="li-pill li-pill-strong">'
            f'<span class="li-dot" style="background:{dot_color};"></span>'
            f"{html.escape(spec.name)}"
            f"</span>"
        )
    if spec is not None:
        pills.append(f'<span class="li-pill">{html.escape(period)}</span>')

    if last_collected_at is not None:
        dt_str = format_br_datetime(last_collected_at)  # type: ignore[arg-type]
        if dt_str != "—":
            pills.append(f'<span class="li-pill">Coleta em {html.escape(dt_str)} · Brasília</span>')

    dot_cls = "li-dot-ok" if db_ok else "li-dot-warn"
    pills.append(
        f'<span class="li-pill">'
        f'<span class="li-dot {dot_cls}"></span>'
        f"{html.escape(db_label)}"
        f"</span>"
    )

    st.markdown(
        f"""
        <div class="li-topbar">
          <div>
            <div class="li-breadcrumb">
              <span>Lottery Intelligence</span>
              <span class="li-breadcrumb-sep">/</span>
              <span>{html.escape(group)}</span>
            </div>
            <h1 class="li-page-title">{html.escape(page_title)}</h1>
          </div>
          <div class="li-topbar-meta">
            {"".join(pills)}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


__all__ = ["render_topbar"]
