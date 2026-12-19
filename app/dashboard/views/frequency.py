"""Frequency page: bar chart, cartela heatmap, rankings and statistical table."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.dashboard.components import (
    KpiItem,
    chart_config,
    csv_download_button,
    frequency_figure,
    frequency_heatmap_figure,
    kpi_strip,
    rank_bar_list,
    section_header,
    show_table,
)
from app.dashboard.data import format_br_float
from app.dashboard.state import get_theme
from app.dashboard.styles.tokens import get_palette, modality_accent
from lottery_intelligence.analytics.reports import LotteryReport
from lottery_intelligence.domain.spec import LotterySpec


def render(*, spec: LotterySpec, frame: pd.DataFrame, report: LotteryReport) -> None:
    """Render the frequency analysis."""
    theme = get_theme()
    p = get_palette(theme)
    accent = modality_accent(spec.slug, theme)

    expected_val = (
        float(report.frequency["expected"].iloc[0]) if not report.frequency.empty else 0.0
    )
    max_row = report.top.iloc[0]
    min_row = report.bottom.iloc[0]

    max_label = spec.numbers.format(int(max_row["number"]))
    min_label = spec.numbers.format(int(min_row["number"]))
    kpi_strip(
        [
            KpiItem(
                label="Esperado por dezena",
                value=format_br_float(expected_val, 2),
                sub=f"Universo de {spec.universe_size} dezenas",
            ),
            KpiItem(
                label="Maior frequência",
                value=f"{int(max_row['count'])}",
                sub=f"Dezena {max_label} ({max_row['percentage']:.1f}%)",
                tone="accent",
            ),
            KpiItem(
                label="Menor frequência",
                value=f"{int(min_row['count'])}",
                sub=f"Dezena {min_label} ({min_row['percentage']:.1f}%)",
            ),
            KpiItem(
                label="Desvios (Bonferroni)",
                value=str(report.expected.significant),
                sub=(
                    f"~{format_br_float(report.expected.expected_false_positives, 1)} "
                    "falsos pos. esperados"
                ),
                tone="warn" if report.expected.significant > 0 else None,
            ),
        ]
    )

    tab_bars, tab_heatmap = st.tabs(["Gráfico de frequência", "Mapa da cartela"])
    with tab_bars:
        st.plotly_chart(
            frequency_figure(report.frequency, spec, theme=theme, height=360),
            width="stretch",
            theme=None,
            config=chart_config(),
            key=f"freq_bar_{spec.slug}_{theme}",
        )
    with tab_heatmap:
        st.plotly_chart(
            frequency_heatmap_figure(report.frequency, spec, theme=theme),
            width="stretch",
            theme=None,
            config=chart_config(),
            key=f"freq_map_{spec.slug}_{theme}",
        )

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    left, right = st.columns(2, gap="medium")
    with left:
        section_header("Mais sorteadas", "Top 10 no recorte")
        top_max = float(report.top["count"].max()) if not report.top.empty else 1.0
        rank_bar_list(
            [
                (
                    spec.numbers.format(int(r["number"])),
                    float(r["count"]) / max(top_max, 1.0),
                    f"{int(r['count'])}x · {r['percentage']:.1f}%",
                )
                for _, r in report.top.iterrows()
            ],
            color=accent,
        )
    with right:
        section_header("Menos sorteadas", "10 menores contagens")
        bot_max = float(report.bottom["count"].max()) if not report.bottom.empty else 1.0
        rank_bar_list(
            [
                (
                    spec.numbers.format(int(r["number"])),
                    float(r["count"]) / max(bot_max, 1.0),
                    f"{int(r['count'])}x · {r['percentage']:.1f}%",
                )
                for _, r in report.bottom.iterrows()
            ],
            color=p.chart_neutral,
        )

    st.markdown("<div style='height:0.75rem'></div>", unsafe_allow_html=True)
    section_header("Observado × esperado", report.expected.summary)

    table_df = _format_expected(report.expected.table, spec)
    f_col, d_col = st.columns([3, 1], vertical_alignment="center")
    only_sig = f_col.toggle("Filtrar apenas desvios significativos", value=False, key="li_freq_sig")
    if only_sig and "Significativo" in table_df.columns:
        table_df = table_df[table_df["Significativo"]]
    with d_col:
        csv_download_button(
            table_df,
            filename=f"{spec.slug}-frequencia.csv",
            key="li_freq_export",
        )

    show_table(table_df, height=340)
    st.caption(
        "Desvio = observado − esperado. "
        "Z-scores próximos de zero indicam variação compatível com o acaso."
    )


def _format_expected(table: pd.DataFrame, spec: LotterySpec) -> pd.DataFrame:
    frame = table.copy()
    frame["Dezena"] = frame["number"].astype(int).map(spec.numbers.format)
    frame["Observado"] = frame["count"].astype(int)
    frame["Esperado"] = frame["expected"].astype(float).round(2)
    frame["Desvio"] = frame["deviation"].astype(float).round(2)
    frame["Z-score"] = frame["zscore"].astype(float).round(2)
    frame["p-valor"] = frame["p_value"].astype(float).round(4)
    cols = ["Dezena", "Observado", "Esperado", "Desvio", "Z-score", "p-valor"]
    if "significant" in frame.columns:
        frame["Significativo"] = frame["significant"].astype(bool)
        cols.append("Significativo")
    return frame[cols]
