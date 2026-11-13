"""Frequency page: chart, rankings and the observed-versus-expected table."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components import frequency_figure, show_table
from lottery_intelligence.analytics.reports import LotteryReport
from lottery_intelligence.domain.spec import LotterySpec


def render(*, spec: LotterySpec, frame: pd.DataFrame, report: LotteryReport) -> None:
    """Render the frequency analysis."""
    st.subheader("Frequência das dezenas")
    st.plotly_chart(frequency_figure(report.frequency, spec), width="stretch")

    left, right = st.columns(2)
    with left:
        st.markdown("**Mais sorteadas**")
        show_table(_format_ranking(report.top, spec))
    with right:
        st.markdown("**Menos sorteadas**")
        show_table(_format_ranking(report.bottom, spec))

    st.markdown("#### Observado × esperado")
    st.caption(report.expected.summary)
    show_table(_format_expected(report.expected.table, spec), height=320)
    st.caption("Desvio = observado − esperado. Z-score perto de zero significa 'nada de especial'.")


def _format_ranking(table: pd.DataFrame, spec: LotterySpec) -> pd.DataFrame:
    frame = table.copy()
    frame["Dezena"] = frame["number"].astype(int).map(spec.numbers.format)
    frame["Vezes"] = frame["count"].astype(int)
    frame["%"] = frame["percentage"].astype(float).round(1)
    return frame[["Dezena", "Vezes", "%"]]


def _format_expected(table: pd.DataFrame, spec: LotterySpec) -> pd.DataFrame:
    frame = table.copy()
    frame["Dezena"] = frame["number"].astype(int).map(spec.numbers.format)
    frame["Observado"] = frame["count"].astype(int)
    frame["Esperado"] = frame["expected"].astype(float).round(2)
    frame["Desvio"] = frame["deviation"].astype(float).round(2)
    frame["Z"] = frame["zscore"].astype(float).round(2)
    frame["p"] = frame["p_value"].astype(float).round(3)
    return frame[["Dezena", "Observado", "Esperado", "Desvio", "Z", "p"]]
