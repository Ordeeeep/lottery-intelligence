"""Compact, tabular-numeral KPI strip inspired by Stripe / Linear dashboards."""

from __future__ import annotations

import html
from dataclasses import dataclass

import streamlit as st


@dataclass(frozen=True)
class KpiItem:
    """Single KPI cell in a unified horizontal strip."""

    label: str
    value: str
    sub: str | None = None
    tone: str | None = None  # "accent" | "warn" | None
    help_text: str | None = None


def kpi_strip(items: list[KpiItem]) -> None:
    """Render a crisp single-border segmented KPI strip."""
    cells: list[str] = []
    for item in items:
        title_attr = f' title="{html.escape(item.help_text)}"' if item.help_text else ""
        sub_cls = "li-kpi-sub"
        if item.tone == "accent":
            sub_cls += " li-kpi-sub-accent"
        elif item.tone == "warn":
            sub_cls += " li-kpi-sub-warn"
        sub_html = f'<div class="{sub_cls}">{html.escape(item.sub)}</div>' if item.sub else ""
        cells.append(
            f'<div class="li-kpi-cell"{title_attr}>'
            f'<div class="li-kpi-label">{html.escape(item.label)}</div>'
            f'<div class="li-kpi-value">{html.escape(item.value)}</div>'
            f"{sub_html}"
            f"</div>"
        )
    n_cols = min(max(len(items), 1), 5)
    st.markdown(
        f'<div class="li-kpi-grid" style="--li-kpi-cols:{n_cols};">{"".join(cells)}</div>',
        unsafe_allow_html=True,
    )


def metric_row(items: list[tuple[str, str, str | None]]) -> None:
    """Backward-compatible tuple signature: ``(label, value, help)``."""
    kpi_strip(
        [
            KpiItem(label=label, value=value, help_text=help_text)
            for label, value, help_text in items
        ]
    )


__all__ = ["KpiItem", "kpi_strip", "metric_row"]
