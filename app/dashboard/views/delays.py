"""Delays page: current gaps in draws, distribution and searchable full table."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.dashboard.components import (
    KpiItem,
    chart_config,
    csv_download_button,
    gaps_figure,
    gaps_histogram_figure,
    kpi_strip,
    rank_bar_list,
    section_header,
    show_table,
)
from app.dashboard.data import format_br_float
from app.dashboard.state import get_theme
from app.dashboard.styles.tokens import get_palette
from lottery_intelligence.analytics.reports import LotteryReport
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.statistics.gaps import gap_table


def render(*, spec: LotterySpec, frame: pd.DataFrame, report: LotteryReport) -> None:
    """Render the delay analysis."""
    theme = get_theme()
    p = get_palette(theme)
    gaps = gap_table(frame, spec)

    max_delay_row = gaps.sort_values("draws_since_last", ascending=False).iloc[0]
    never_count = int(gaps["never_drawn"].sum()) if "never_drawn" in gaps.columns else 0
    max_hist_gap = int(gaps["max_gap"].max()) if "max_gap" in gaps.columns else 0

    kpi_strip(
        [
            KpiItem(
                label="Maior atraso atual",
                value=f"{int(max_delay_row['draws_since_last'])}",
                sub=f"Dezena {spec.numbers.format(int(max_delay_row['number']))} (em sorteios)",
                tone="warn",
            ),
            KpiItem(
                label="Atraso médio",
                value=format_br_float(report.gap_stats["mean_gap"], 1),
                sub="Sorteios desde a última aparição",
            ),
            KpiItem(
                label="Maior lacuna histórica",
                value=str(max_hist_gap),
                sub="Máximo registrado no recorte",
            ),
            KpiItem(
                label="Nunca sorteadas",
                value=str(never_count),
                sub=f"No recorte de {report.draws} sorteios",
            ),
        ]
    )

    st.plotly_chart(
        gaps_figure(gaps, spec, mean_gap=report.gap_stats["mean_gap"], theme=theme, height=340),
        width="stretch",
        theme=None,
        config=chart_config(),
        key=f"gaps_bar_{spec.slug}_{theme}",
    )

    left, right = st.columns([1.15, 0.85], gap="medium")
    with left:
        section_header("Distribuição dos atrasos atuais", "Histograma de ausência")
        st.plotly_chart(
            gaps_histogram_figure(gaps, theme=theme, height=285),
            width="stretch",
            theme=None,
            config=chart_config(),
            key=f"gaps_hist_{spec.slug}_{theme}",
        )
    with right:
        section_header("Mais atrasadas", "Top 8 dezenas")
        top8 = gaps.sort_values("draws_since_last", ascending=False).head(8)
        top_max = float(top8["draws_since_last"].max()) if not top8.empty else 1.0
        rank_bar_list(
            [
                (
                    spec.numbers.format(int(r["number"])),
                    float(r["draws_since_last"]) / max(top_max, 1.0),
                    f"{int(r['draws_since_last'])} sort.",
                )
                for _, r in top8.iterrows()
            ],
            color=p.warning,
        )

    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
    section_header("Tabela completa de atrasos", "Medido em número de sorteios")

    formatted = _format(gaps, spec)
    f_col, c_col, d_col = st.columns([2, 1.2, 1], vertical_alignment="center")
    search = f_col.text_input(
        "Buscar dezena",
        placeholder="Filtrar dezena (ex.: 14)",
        key="li_delay_search",
        label_visibility="collapsed",
    ).strip()
    sort_by = c_col.selectbox(
        "Ordenar",
        ["Maior atraso", "Ordem numérica", "Maior lacuna histórica"],
        key="li_delay_sort",
        label_visibility="collapsed",
    )
    if search:
        formatted = formatted[formatted["Dezena"].str.contains(search, na=False)]
    if sort_by == "Maior atraso":
        formatted = formatted.sort_values("Atraso", ascending=False)
    elif sort_by == "Ordem numérica":
        formatted = formatted.sort_values("Dezena", ascending=True)
    else:
        formatted = formatted.sort_values("Maior atraso", ascending=False)

    with d_col:
        csv_download_button(
            formatted,
            filename=f"{spec.slug}-atrasos.csv",
            key="li_delay_export",
        )

    show_table(formatted, height=340)
    st.caption(
        "Atraso alto não significa maior chance no próximo concurso: cada sorteio é independente. "
        "A medição em sorteios permite comparar períodos com calendários diferentes."
    )


def _format(gaps: pd.DataFrame, spec: LotterySpec) -> pd.DataFrame:
    frame = gaps.copy()
    frame["Dezena"] = frame["number"].astype(int).map(spec.numbers.format)
    frame["Atraso"] = frame["draws_since_last"].astype(int)
    frame["Último concurso"] = frame["last_contest"].astype("Int64").mask(lambda v: v == 0)
    frame["Última data"] = pd.to_datetime(frame["last_draw_date"]).dt.strftime("%d/%m/%Y")
    frame["Maior atraso"] = frame["max_gap"].astype(int)
    frame["Nunca saiu"] = frame["never_drawn"].astype(bool)
    return frame[
        ["Dezena", "Atraso", "Último concurso", "Última data", "Maior atraso", "Nunca saiu"]
    ]
