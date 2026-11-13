"""Delays page: how long each number has been missing."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components import gaps_figure, show_table
from lottery_intelligence.analytics.reports import LotteryReport
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.statistics.gaps import gap_table


def render(*, spec: LotterySpec, frame: pd.DataFrame, report: LotteryReport) -> None:
    """Render the delay analysis."""
    st.subheader("Dezenas atrasadas")
    st.caption(
        "Atraso = sorteios desde a última aparição. Medir em sorteios (e não em dias) "
        "é o único jeito comparável, porque o calendário de sorteios mudou várias vezes."
    )

    gaps = gap_table(frame, spec)
    st.plotly_chart(gaps_figure(gaps, spec), width="stretch")

    with st.expander("Ver tabela completa", expanded=True):
        show_table(_format(gaps, spec), height=360)

    st.caption(
        "Atraso alto não significa que a dezena vai sair: cada sorteio é independente. "
        f"Neste recorte, a média de atraso é {report.gap_stats['mean_gap']:.1f} sorteios."
    )


def _format(gaps: pd.DataFrame, spec: LotterySpec) -> pd.DataFrame:
    frame = gaps.copy()
    frame["Dezena"] = frame["number"].astype(int).map(spec.numbers.format)
    frame["Atraso"] = frame["draws_since_last"].astype(int)
    frame["Último concurso"] = frame["last_contest"].fillna(0).astype(int).replace(0, pd.NA)
    frame["Última data"] = pd.to_datetime(frame["last_draw_date"]).dt.strftime("%d/%m/%Y")
    frame["Maior atraso"] = frame["max_gap"].astype(int)
    frame["Nunca saiu"] = frame["never_drawn"].astype(bool)
    return frame[
        ["Dezena", "Atraso", "Último concurso", "Última data", "Maior atraso", "Nunca saiu"]
    ]
