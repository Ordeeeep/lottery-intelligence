"""Reusable UI pieces: disclaimer, metric cards and Plotly charts.

Charts take the frames produced by ``statistics``/``analytics`` and never
recompute anything, so the dashboard shows exactly the same numbers as the CLI.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from lottery_intelligence.domain.spec import LotterySpec

ACCENT = "#2E7D32"
ACCENT_SOFT = "#A5D6A7"
EXPECTED = "#9E9E9E"
WARNING = "#E65100"

_BASE_LAYOUT: dict[str, Any] = {
    "height": 360,
    "margin": {"l": 10, "r": 10, "t": 40, "b": 10},
    "plot_bgcolor": "rgba(0,0,0,0)",
    "paper_bgcolor": "rgba(0,0,0,0)",
}

BAND_COLORS = ["#1B5E20", "#388E3C", "#81C784", "#C8E6C9", "#F1F8E9"]


def _style(figure: go.Figure, title: str) -> go.Figure:
    figure.update_layout(title=title, **_BASE_LAYOUT)
    figure.update_xaxes(showgrid=False)
    figure.update_yaxes(gridcolor="rgba(0,0,0,0.05)")
    return figure


def frequency_figure(table: pd.DataFrame, spec: LotterySpec) -> go.Figure:
    """Counts per number, with the theoretical expected count as a dashed line."""
    figure = px.bar(
        table,
        x="number",
        y="count",
        labels={"number": "Dezena", "count": "Vezes sorteada"},
        color_discrete_sequence=[ACCENT],
    )
    expected = float(table["expected"].iloc[0]) if not table.empty else 0.0
    if expected:
        figure.add_hline(
            y=expected,
            line_dash="dash",
            line_color=EXPECTED,
            annotation_text=f"esperado {expected:.1f}",
            annotation_position="top right",
        )
    figure.update_xaxes(dtick=max(1, spec.universe_size // 12))
    return _style(figure, "Frequência observada × esperada")


def parity_figure(summary: pd.DataFrame) -> go.Figure:
    """Distribution of even/odd splits."""
    frame = summary.copy()
    frame["split"] = frame["evens"].astype(str) + "/" + frame["odds"].astype(str)
    figure = px.bar(
        frame,
        x="split",
        y="percentage",
        labels={"split": "Pares/ímpares", "percentage": "% dos sorteios"},
        color_discrete_sequence=[ACCENT],
    )
    return _style(figure, "Distribuição de pares e ímpares")


def bands_figure(summary: pd.DataFrame) -> go.Figure:
    """Observed versus expected share per numeric band."""
    melted = summary.melt(
        id_vars="band",
        value_vars=["observed_percentage", "expected_percentage"],
        var_name="tipo",
        value_name="percentual",
    )
    melted["tipo"] = melted["tipo"].map(
        {"observed_percentage": "observado", "expected_percentage": "esperado"}
    )
    figure = px.bar(
        melted,
        x="band",
        y="percentual",
        color="tipo",
        barmode="group",
        labels={"band": "Faixa", "percentual": "% dos números"},
        color_discrete_map={"observado": ACCENT, "esperado": EXPECTED},
    )
    return _style(figure, "Distribuição por faixa numérica")


def sums_figure(distribution: pd.DataFrame) -> go.Figure:
    """Histogram of the sums of each draw."""
    frame = distribution.copy()
    frame["faixa"] = frame.apply(
        lambda row: f"{float(row['low']):.0f}–{float(row['high']):.0f}", axis=1
    )
    figure = px.bar(
        frame,
        x="faixa",
        y="draws",
        labels={"faixa": "Soma das dezenas", "draws": "Sorteios"},
        color_discrete_sequence=[ACCENT],
    )
    return _style(figure, "Distribuição das somas")


def gaps_figure(delays: pd.DataFrame, spec: LotterySpec) -> go.Figure:
    """Current gap per number, in draws."""
    figure = px.bar(
        delays.sort_values("number"),
        x="number",
        y="draws_since_last",
        labels={"number": "Dezena", "draws_since_last": "Sorteios sem sair"},
        color_discrete_sequence=[WARNING],
    )
    figure.update_xaxes(dtick=max(1, spec.universe_size // 12))
    return _style(figure, "Atraso atual de cada dezena")


def delta_figure(comparison: pd.DataFrame) -> go.Figure:
    """Percentage-point difference in frequency between two periods."""
    figure = px.bar(
        comparison,
        x="number",
        y="delta_pct",
        labels={"number": "Dezena", "delta_pct": "Variação (p.p.)"},
        color_discrete_sequence=[ACCENT],
    )
    figure.add_hline(y=0, line_color=EXPECTED, line_width=1)
    return _style(figure, "Variação da frequência entre períodos")


def disclaimer_banner() -> None:
    """The non-negotiable warning, shown on every page."""
    st.markdown(
        f"""
        <div style="border-left:5px solid {WARNING}; background:#FFF3E0; padding:0.75rem 1rem;
                    border-radius:6px; color:#4E342E; margin-bottom:1rem;">
          <strong>Sorteios são aleatórios e independentes.</strong>
          Frequência, atraso e padrões descrevem o passado e
          <strong>não</strong> preveem o próximo resultado.
          Nenhuma estratégia aumenta a probabilidade de ganhar.
        </div>
        """,
        unsafe_allow_html=True,
    )


def metric_row(items: list[tuple[str, str, str | None]]) -> None:
    """Render a row of metric cards: ``(label, value, help)``."""
    columns = st.columns(len(items))
    for column, (label, value, help_text) in zip(columns, items, strict=True):
        column.metric(label, value, help=help_text)


def show_table(
    frame: pd.DataFrame,
    *,
    height: int | None = None,
    column_config: dict[str, Any] | None = None,
) -> None:
    """Consistent dataframe rendering."""
    kwargs: dict[str, Any] = {"hide_index": True, "width": "stretch"}
    if height is not None:
        kwargs["height"] = height
    if column_config is not None:
        kwargs["column_config"] = column_config
    st.dataframe(frame, **kwargs)


__all__ = [
    "bands_figure",
    "delta_figure",
    "disclaimer_banner",
    "frequency_figure",
    "gaps_figure",
    "metric_row",
    "parity_figure",
    "show_table",
    "sums_figure",
]
