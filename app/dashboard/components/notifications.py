"""Notifications, statistical disclaimer banner, section headers and empty states."""

from __future__ import annotations

import html

import streamlit as st

_INFO_ICON_SVG = (
    '<svg class="li-disclaimer-icon" width="15" height="15" viewBox="0 0 24 24" '
    'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
    'stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="12" cy="12" r="10"/>'
    '<line x1="12" y1="8" x2="12" y2="12"/>'
    '<line x1="12" y1="16" x2="12.01" y2="16"/>'
    "</svg>"
)


def disclaimer_banner() -> None:
    """Compact, non-negotiable randomness warning shown on every page."""
    st.markdown(
        f"""
        <div class="li-disclaimer" role="note" aria-label="Aviso estatístico">
          {_INFO_ICON_SVG}
          <div>
            <strong>Sorteios são aleatórios e independentes.</strong>
            O histórico não prevê o próximo resultado nem aumenta as chances de ganhar.
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_header(title: str, subtitle: str | None = None) -> None:
    """Minimal horizontal section header with optional right-aligned context."""
    sub_html = f'<span class="li-section-sub">{html.escape(subtitle)}</span>' if subtitle else ""
    st.markdown(
        f"""
        <div class="li-section-header">
          <h3 class="li-section-title">{html.escape(title)}</h3>
          {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def empty_state(title: str, description: str, *, code_hint: str | None = None) -> None:
    """Structured, calm empty state with optional CLI command hint."""
    st.markdown(
        f"""
        <div class="li-empty-state">
          <div class="li-empty-title">{html.escape(title)}</div>
          <div class="li-empty-desc">{html.escape(description)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if code_hint:
        st.code(code_hint, language="bash")


def badge_html(text: str, tone: str = "neutral") -> str:
    """Render a minimal semantic inline badge."""
    tone_cls = {
        "ok": "li-badge-ok",
        "warn": "li-badge-warn",
        "danger": "li-badge-danger",
        "info": "li-badge-info",
    }.get(tone, "")
    return f'<span class="li-badge {tone_cls}">{html.escape(text)}</span>'


__all__ = ["badge_html", "disclaimer_banner", "empty_state", "section_header"]
