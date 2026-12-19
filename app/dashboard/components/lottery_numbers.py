"""Flat, typographic lottery number tiles (zero 3D balls or casino effects)."""

from __future__ import annotations

from collections.abc import Sequence

import streamlit as st

from lottery_intelligence.domain.spec import LotterySpec


def number_tiles_html(
    numbers: Sequence[int],
    spec: LotterySpec,
    *,
    compact: bool = False,
    accent: bool = False,
    highlight: set[int] | None = None,
) -> str:
    """Return HTML for an aligned row of flat monospace number tiles."""
    size_cls = " li-num-sm" if compact else ""
    highlight_set = highlight or set()
    tiles = []
    for number in numbers:
        is_accent = accent or (number in highlight_set)
        accent_cls = " li-num-accent" if is_accent else ""
        label = spec.numbers.format(int(number))
        tiles.append(f'<span class="li-num{size_cls}{accent_cls}">{label}</span>')
    return f'<div class="li-numbers-row">{"".join(tiles)}</div>'


def latest_result_bar(
    *,
    spec: LotterySpec,
    contest: int,
    draw_date_str: str,
    numbers: Sequence[int],
    repeat_count: int | None = None,
) -> None:
    """Render the latest draw strip with contest metadata and summary stats."""
    total = sum(numbers)
    evens = sum(1 for value in numbers if value % 2 == 0)
    odds = len(numbers) - evens
    repeat_html = ""
    if repeat_count is not None:
        repeat_html = (
            '<div class="li-mini-stat">'
            '<span class="li-mini-stat-label">Repetidas</span>'
            f'<span class="li-mini-stat-value">{repeat_count}</span>'
            "</div>"
        )

    st.markdown(
        f"""
        <div class="li-result-bar">
          <div class="li-result-meta">
            <span class="li-result-label">Último sorteio</span>
            <span class="li-result-contest">Concurso {contest}</span>
            <span class="li-result-date">{draw_date_str}</span>
          </div>
          {number_tiles_html(numbers, spec, accent=True)}
          <div class="li-result-stats">
            <div class="li-mini-stat">
              <span class="li-mini-stat-label">Soma</span>
              <span class="li-mini-stat-value">{total}</span>
            </div>
            <div class="li-mini-stat">
              <span class="li-mini-stat-label">Par/Ímpar</span>
              <span class="li-mini-stat-value">{evens}/{odds}</span>
            </div>
            {repeat_html}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def rank_bar_list(
    rows: Sequence[tuple[str, float, str]],
    *,
    color: str,
) -> None:
    """Render a compact horizontal bar list: ``(label, ratio_0_to_1, value_text)``."""
    items = []
    for label, ratio, value_text in rows:
        pct = max(2.0, min(100.0, ratio * 100.0))
        items.append(
            f'<div class="li-rank-row">'
            f'<span class="li-num li-num-sm">{label}</span>'
            f'<div class="li-rank-bar-track">'
            f'<div class="li-rank-bar-fill" style="width:{pct:.1f}%;background:{color};"></div>'
            f"</div>"
            f'<span class="li-rank-value">{value_text}</span>'
            f"</div>"
        )
    st.markdown(f'<div class="li-rank-list">{"".join(items)}</div>', unsafe_allow_html=True)


__all__ = ["latest_result_bar", "number_tiles_html", "rank_bar_list"]
