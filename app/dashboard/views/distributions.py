"""Distributions page: parity, bands, sums, sequences and repeats."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components import bands_figure, parity_figure, show_table, sums_figure
from lottery_intelligence.analytics.reports import LotteryReport
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.statistics.distributions import (
    repeats_table,
    sum_distribution,
    sum_table,
)


def render(*, spec: LotterySpec, frame: pd.DataFrame, report: LotteryReport) -> None:
    """Render the distribution analyses in tabs."""
    st.subheader("Distribuições")
    parity_tab, bands_tab, sums_tab, sequences_tab, repeats_tab = st.tabs(
        ["Pares/ímpares", "Faixas", "Somas", "Sequências", "Repetições"]
    )

    with parity_tab:
        st.plotly_chart(parity_figure(report.parity), width="stretch")
        show_table(_format_parity(report.parity))

    with bands_tab:
        st.plotly_chart(bands_figure(report.bands), width="stretch")
        show_table(_format_bands(report.bands))
        st.caption("A expectativa de cada faixa é proporcional ao tamanho dela no universo.")

    with sums_tab:
        sums = sum_table(frame)
        st.plotly_chart(sums_figure(sum_distribution(sums)), width="stretch")
        st.caption(
            f"Média {report.sums['mean']:.1f} · desvio {report.sums['std']:.1f} · "
            f"mediana {report.sums['median']:.1f} · mínima {report.sums['min']:.0f} · "
            f"máxima {report.sums['max']:.0f}"
        )

    with sequences_tab:
        show_table(_format_sequences(report.sequences))
        st.caption(
            "Pares e trincas consecutivas: quantas sequências como 12-13 ou 12-13-14 "
            "aparecem em cada sorteio."
        )

    with repeats_tab:
        repeats = repeats_table(frame)
        st.caption(
            f"Média de {report.repeats['mean']:.2f} dezenas repetidas do concurso anterior · "
            f"nada repetiu em {report.repeats['zero_percentage']:.1f}% dos casos"
        )
        show_table(_format_repeats(repeats), height=320)


def _format_parity(summary: pd.DataFrame) -> pd.DataFrame:
    frame = summary.copy()
    frame["Pares/ímpares"] = (
        frame["evens"].astype(int).astype(str) + "/" + frame["odds"].astype(str)
    )
    frame["Sorteios"] = frame["draws"].astype(int)
    frame["%"] = frame["percentage"].astype(float).round(1)
    return frame[["Pares/ímpares", "Sorteios", "%"]]


def _format_bands(summary: pd.DataFrame) -> pd.DataFrame:
    frame = summary.copy()
    frame["Faixa"] = frame["band"]
    frame["Números"] = frame["numbers"].astype(int)
    frame["Observado %"] = frame["observed_percentage"].astype(float).round(1)
    frame["Esperado %"] = frame["expected_percentage"].astype(float).round(1)
    return frame[["Faixa", "Números", "Observado %", "Esperado %"]]


def _format_sequences(summary: pd.DataFrame) -> pd.DataFrame:
    frame = summary.copy()
    frame["Tipo"] = frame["kind"].map(
        {"consecutive_pairs": "Pares", "consecutive_triples": "Trincas"}
    )
    frame["Ocorrências por sorteio"] = frame["count"].astype(int)
    frame["Sorteios"] = frame["draws"].astype(int)
    frame["%"] = frame["percentage"].astype(float).round(1)
    return frame[["Tipo", "Ocorrências por sorteio", "Sorteios", "%"]]


def _format_repeats(repeats: pd.DataFrame) -> pd.DataFrame:
    frame = repeats.tail(15).copy()
    frame["Concurso"] = frame["contest"].astype(int)
    frame["Anterior"] = frame["previous_contest"].astype(int)
    frame["Repetidas"] = frame["repeated"].astype(int)
    return frame[["Anterior", "Concurso", "Repetidas"]]
