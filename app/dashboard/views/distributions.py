"""Distributions page: parity, bands, sums, sequences, repeats and correlations."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.dashboard.components import (
    KpiItem,
    bands_figure,
    chart_config,
    cooccurrence_heatmap_figure,
    kpi_strip,
    parity_figure,
    repeats_series_figure,
    show_table,
    sums_boxplot_figure,
    sums_figure,
)
from app.dashboard.data import format_br_float
from app.dashboard.state import get_theme
from lottery_intelligence.analytics.reports import LotteryReport
from lottery_intelligence.domain.spec import LotterySpec, NumberOrder
from lottery_intelligence.statistics.distributions import (
    repeats_table,
    sum_distribution,
    sum_table,
)


def render(*, spec: LotterySpec, frame: pd.DataFrame, report: LotteryReport) -> None:
    """Render the distribution and correlation analyses in tabs."""
    theme = get_theme()

    parity_tab, bands_tab, sums_tab, seq_tab, rep_tab, corr_tab = st.tabs(
        ["Pares e ímpares", "Faixas", "Somas", "Sequências", "Repetições", "Correlações"]
    )

    with parity_tab:
        left, right = st.columns([1.45, 1], gap="medium")
        with left:
            st.plotly_chart(
                parity_figure(report.parity, theme=theme, height=340),
                width="stretch",
                theme=None,
                config=chart_config(),
                key=f"dist_parity_{spec.slug}_{theme}",
            )
        with right:
            show_table(_format_parity(report.parity), height=340)

    with bands_tab:
        left, right = st.columns([1.45, 1], gap="medium")
        with left:
            st.plotly_chart(
                bands_figure(report.bands, theme=theme, height=340),
                width="stretch",
                theme=None,
                config=chart_config(),
                key=f"dist_bands_{spec.slug}_{theme}",
            )
        with right:
            show_table(_format_bands(report.bands), height=340)
        st.caption("A expectativa de cada faixa é proporcional à sua participação no universo.")

    with sums_tab:
        sums = sum_table(frame)
        kpi_strip(
            [
                KpiItem(label="Média", value=format_br_float(report.sums["mean"], 1)),
                KpiItem(label="Mediana", value=format_br_float(report.sums["median"], 1)),
                KpiItem(label="Desvio padrão", value=format_br_float(report.sums["std"], 1)),
                KpiItem(label="Mínima", value=f"{report.sums['min']:.0f}"),
                KpiItem(label="Máxima", value=f"{report.sums['max']:.0f}"),
            ]
        )
        st.plotly_chart(
            sums_figure(
                sum_distribution(sums),
                mean_sum=report.sums["mean"],
                theme=theme,
                height=320,
            ),
            width="stretch",
            theme=None,
            config=chart_config(),
            key=f"dist_sums_{spec.slug}_{theme}",
        )
        st.plotly_chart(
            sums_boxplot_figure(sums, theme=theme, height=220),
            width="stretch",
            theme=None,
            config=chart_config(),
            key=f"dist_sums_box_{spec.slug}_{theme}",
        )

    with seq_tab:
        show_table(_format_sequences(report.sequences))
        st.caption(
            "Pares e trincas consecutivas indicam quantas sequências adjacentes "
            "(como 12–13 ou 12–13–14) aparecem em cada sorteio."
        )

    with rep_tab:
        repeats = repeats_table(frame)
        kpi_strip(
            [
                KpiItem(
                    label="Média de repetições",
                    value=format_br_float(report.repeats["mean"], 2),
                    sub="Do concurso anterior",
                ),
                KpiItem(
                    label="Sem repetições",
                    value=f"{format_br_float(report.repeats['zero_percentage'], 1)}%",
                    sub="Dos concursos analisados",
                ),
            ]
        )
        if not repeats.empty:
            st.plotly_chart(
                repeats_series_figure(
                    repeats,
                    mean_repeats=report.repeats["mean"],
                    theme=theme,
                    height=300,
                ),
                width="stretch",
                theme=None,
                config=chart_config(),
                key=f"dist_rep_{spec.slug}_{theme}",
            )
            show_table(_format_repeats(repeats), height=280)

    with corr_tab:
        if spec.numbers.order is NumberOrder.COLUMN:
            st.info(
                "A matriz de coocorrência não se aplica a modalidades posicionais por coluna "
                f"(como {spec.name}), nas quais cada dígito é sorteado de forma independente."
            )
        else:
            max_n = min(spec.universe_size, 18)
            limit = st.slider(
                "Quantidade de dezenas na matriz",
                min_value=min(6, max_n),
                max_value=max_n,
                value=min(14, max_n),
                key="li_corr_top_n",
            )
            st.plotly_chart(
                cooccurrence_heatmap_figure(
                    frame,
                    spec,
                    max_numbers=int(limit),
                    theme=theme,
                    height=440,
                ),
                width="stretch",
                theme=None,
                config=chart_config(),
                key=f"dist_corr_{spec.slug}_{theme}_{int(limit)}",
            )
            st.caption(
                "Coocorrência conta quantas vezes dois números saíram no mesmo concurso. "
                "Em sorteios uniformes e independentes, os pares variam por flutuação amostral."
            )


def _format_parity(summary: pd.DataFrame) -> pd.DataFrame:
    frame = summary.copy()
    frame["Pares/Ímpares"] = (
        frame["evens"].astype(int).astype(str) + "/" + frame["odds"].astype(int).astype(str)
    )
    frame["Sorteios"] = frame["draws"].astype(int)
    frame["%"] = frame["percentage"].astype(float).round(1)
    return frame[["Pares/Ímpares", "Sorteios", "%"]]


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
    frame = repeats.tail(20).copy()
    frame["Anterior"] = frame["previous_contest"].astype(int)
    frame["Concurso"] = frame["contest"].astype(int)
    frame["Repetidas"] = frame["repeated"].astype(int)
    return frame[["Anterior", "Concurso", "Repetidas"]].iloc[::-1]
