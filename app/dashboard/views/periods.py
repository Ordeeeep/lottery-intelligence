"""Period comparison page: before versus after a split contest."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.dashboard.components import (
    KpiItem,
    chart_config,
    csv_download_button,
    delta_figure,
    kpi_strip,
    section_header,
    show_table,
)
from app.dashboard.data import format_br_int
from app.dashboard.state import get_theme
from lottery_intelligence.analytics.reports import LotteryReport, period_comparison
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.exceptions import InsufficientDataError
from lottery_intelligence.statistics.frames import draw_count
from lottery_intelligence.statistics.periods import split_at_contest


def render(*, spec: LotterySpec, frame: pd.DataFrame, report: LotteryReport) -> None:
    """Render the historical period comparison."""
    theme = get_theme()
    contests = sorted(int(value) for value in frame["contest"].unique())
    if len(contests) < 2:
        st.info("São necessários pelo menos dois concursos para comparar períodos.")
        return

    section_header("Ponto de corte histórico", f"Concursos {contests[0]}–{contests[-1]}")
    split = st.slider(
        "Concurso de corte",
        min_value=contests[0] + 1,
        max_value=contests[-1],
        value=contests[len(contests) // 2],
        help=(
            "O período 'antes' reúne os concursos anteriores ao corte; "
            "'depois' inclui o corte em diante."
        ),
    )

    before, after = split_at_contest(frame, split)
    try:
        comparison = period_comparison(frame, spec, split_contest=split)
    except InsufficientDataError as error:
        st.warning(str(error))
        return

    max_gain = comparison.iloc[0]
    max_drop = comparison.iloc[-1]

    kpi_strip(
        [
            KpiItem(label="Concurso de corte", value=str(split), sub="Início do período recente"),
            KpiItem(
                label="Sorteios antes",
                value=format_br_int(draw_count(before)),
                sub=f"{contests[0]}–{split - 1}",
            ),
            KpiItem(
                label="Sorteios depois",
                value=format_br_int(draw_count(after)),
                sub=f"{split}–{contests[-1]}",
            ),
            KpiItem(
                label="Maior alta",
                value=f"{max_gain['delta_pct']:+.2f} p.p.",
                sub=f"Dezena {spec.numbers.format(int(max_gain['number']))}",
                tone="accent",
            ),
            KpiItem(
                label="Maior queda",
                value=f"{max_drop['delta_pct']:+.2f} p.p.",
                sub=f"Dezena {spec.numbers.format(int(max_drop['number']))}",
                tone="warn",
            ),
        ]
    )

    st.plotly_chart(
        delta_figure(comparison, spec, theme=theme, height=360),
        width="stretch",
        theme=None,
        config=chart_config(),
        key=f"per_delta_{spec.slug}_{theme}_{split}",
    )

    table_df = _format(comparison, spec)
    h_left, h_right = st.columns([3, 1], vertical_alignment="center")
    h_left.caption(
        "A comparação usa pontos percentuais (p.p.) porque os períodos têm tamanhos "
        "diferentes. Oscilações pequenas representam ruído amostral."
    )
    with h_right:
        csv_download_button(
            table_df,
            filename=f"{spec.slug}-periodos-corte-{split}.csv",
            key="li_periods_export",
        )

    show_table(table_df, height=340)


def _format(comparison: pd.DataFrame, spec: LotterySpec) -> pd.DataFrame:
    frame = comparison.copy()
    frame["Dezena"] = frame["number"].astype(int).map(spec.numbers.format)
    frame["Antes %"] = frame["before_pct"].astype(float).round(2)
    frame["Depois %"] = frame["after_pct"].astype(float).round(2)
    frame["Variação (p.p.)"] = frame["delta_pct"].astype(float).round(2)
    return frame[["Dezena", "Antes %", "Depois %", "Variação (p.p.)"]].sort_values(
        "Variação (p.p.)", ascending=False
    )
