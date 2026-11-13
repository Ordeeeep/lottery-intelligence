"""Period comparison page: frequency before versus after a split contest."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components import delta_figure, show_table
from lottery_intelligence.analytics.reports import LotteryReport, period_comparison
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.exceptions import InsufficientDataError
from lottery_intelligence.statistics.frames import draw_count
from lottery_intelligence.statistics.periods import split_at_contest


def render(*, spec: LotterySpec, frame: pd.DataFrame, report: LotteryReport) -> None:
    """Render the period comparison."""
    st.subheader("Comparação entre períodos")
    contests = sorted(int(value) for value in frame["contest"].unique())
    if len(contests) < 2:
        st.info("São necessários pelo menos dois concursos para comparar períodos.")
        return

    split = st.slider(
        "Concurso de corte",
        min_value=contests[0] + 1,
        max_value=contests[-1],
        value=_default_split(contests),
        help="O período 'antes' inclui os concursos anteriores a este corte.",
    )

    before, after = split_at_contest(frame, split)
    left, right = st.columns(2)
    left.metric("Sorteios antes", f"{draw_count(before):,}".replace(",", "."))
    right.metric("Sorteios depois", f"{draw_count(after):,}".replace(",", "."))

    try:
        comparison = period_comparison(frame, spec, split_contest=split)
    except InsufficientDataError as error:
        st.warning(str(error))
        return

    st.plotly_chart(delta_figure(comparison), width="stretch")

    show_table(_format(comparison))
    st.caption(
        "Variação em pontos percentuais, porque os dois períodos têm tamanhos diferentes. "
        "Movimentos de poucos pontos são ruído amostral, não tendência."
    )


def _default_split(contests: list[int]) -> int:
    return contests[len(contests) // 2]


def _format(comparison: pd.DataFrame) -> pd.DataFrame:
    frame = comparison.copy()
    frame["Dezena"] = frame["number"].astype(int)
    frame["Antes %"] = frame["before_pct"].astype(float).round(2)
    frame["Depois %"] = frame["after_pct"].astype(float).round(2)
    frame["Variação (p.p.)"] = frame["delta_pct"].astype(float).round(2)
    return frame[["Dezena", "Antes %", "Depois %", "Variação (p.p.)"]].sort_values(
        "Variação (p.p.)", ascending=False
    )
