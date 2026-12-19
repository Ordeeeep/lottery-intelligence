"""Unified, theme-aware Plotly visualization library for Lottery Intelligence.

Every chart receives precomputed DataFrames from ``statistics`` / ``analytics``
/ ``models`` and never recomputes domain logic. Colors, gridlines, typography
and tooltips adapt automatically to the active Dark or Light theme.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go  # type: ignore[import-untyped]

from app.dashboard.styles.tokens import (
    FONT_MONO,
    FONT_SANS,
    ThemeMode,
    ThemePalette,
    get_palette,
    modality_accent,
)
from lottery_intelligence.domain.spec import LotterySpec, NumberOrder
from lottery_intelligence.models.experiments import BacktestResult
from lottery_intelligence.statistics.frames import draw_sequence

_CHART_CONFIG: dict[str, Any] = {
    "displaylogo": False,
    "responsive": True,
    "modeBarButtonsToRemove": [
        "select2d",
        "lasso2d",
        "autoScale2d",
        "toggleSpikelines",
        "hoverCompareCartesian",
    ],
}


def chart_config() -> dict[str, Any]:
    """Shared Plotly modebar/responsiveness config."""
    return dict(_CHART_CONFIG)


def _apply_theme(
    figure: go.Figure,
    *,
    title: str,
    theme: ThemeMode = "dark",
    height: int = 340,
    x_title: str | None = None,
    y_title: str | None = None,
    show_legend: bool = False,
) -> go.Figure:
    p: ThemePalette = get_palette(theme)
    figure.update_layout(
        template="none",
        title={
            "text": title,
            "x": 0.0,
            "xanchor": "left",
            "y": 0.96,
            "font": {"family": FONT_SANS, "size": 13, "color": p.text},
        },
        height=height,
        margin={"l": 50, "r": 24, "t": 44, "b": 56 if show_legend else 42},
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font={"family": FONT_SANS, "size": 11, "color": p.text_secondary},
        separators=",.",
        showlegend=show_legend,
        legend={
            "orientation": "h",
            "yanchor": "top",
            "y": -0.22,
            "xanchor": "left",
            "x": 0.0,
            "font": {"size": 11, "color": p.text_secondary},
            "bgcolor": "rgba(0,0,0,0)",
        },
        hoverlabel={
            "bgcolor": p.surface_elevated,
            "bordercolor": p.border,
            "font": {"family": FONT_MONO, "size": 11, "color": p.text},
        },
        bargap=0.22,
    )
    figure.update_xaxes(
        title_text=x_title,
        title_font={"size": 11, "color": p.text_muted},
        title_standoff=10,
        automargin=True,
        showgrid=False,
        showline=True,
        linecolor=p.border,
        linewidth=1,
        tickfont={"family": FONT_MONO, "size": 10, "color": p.text_muted},
        zeroline=False,
    )
    figure.update_yaxes(
        title_text=y_title,
        title_font={"size": 11, "color": p.text_muted},
        title_standoff=10,
        automargin=True,
        showgrid=True,
        gridcolor=p.grid,
        gridwidth=1,
        showline=False,
        tickfont={"family": FONT_MONO, "size": 10, "color": p.text_muted},
        zeroline=False,
    )
    return figure


def frequency_figure(
    table: pd.DataFrame,
    spec: LotterySpec,
    *,
    theme: ThemeMode = "dark",
    height: int = 340,
) -> go.Figure:
    """Observed counts per number against the theoretical expected line."""
    p = get_palette(theme)
    accent = modality_accent(spec.slug, theme)
    expected = float(table["expected"].iloc[0]) if not table.empty else 0.0

    labels = table["number"].astype(int).map(spec.numbers.format).tolist()
    counts = table["count"].astype(int).tolist()
    pcts = (
        table["percentage"].astype(float).tolist()
        if "percentage" in table.columns
        else [0.0] * len(counts)
    )
    customdata = [[expected, pct] for pct in pcts]

    figure = go.Figure(
        data=[
            go.Bar(
                x=labels,
                y=counts,
                name="Observado",
                marker={
                    "color": accent,
                    "opacity": 0.88,
                    "line": {"width": 0},
                },
                customdata=customdata,
                hovertemplate=(
                    "Dezena <b>%{x}</b><br>"
                    "Observado: <b>%{y}</b><br>"
                    "Esperado: %{customdata[0]:.1f}<br>"
                    "Participação: %{customdata[1]:.2f}%<extra></extra>"
                ),
            )
        ]
    )
    if expected:
        figure.add_hline(
            y=expected,
            line_dash="dash",
            line_width=1.5,
            line_color=p.chart_neutral,
        )
    step = max(1, spec.universe_size // 15)
    figure.update_xaxes(type="category", dtick=step)
    return _apply_theme(
        figure,
        title=f"Média teórica de {expected:.1f} aparições por dezena".replace(".", ","),
        theme=theme,
        height=height,
        y_title="Aparições",
    )


def frequency_heatmap_figure(
    table: pd.DataFrame,
    spec: LotterySpec,
    *,
    theme: ThemeMode = "dark",
    height: int = 300,
) -> go.Figure:
    """Grid heatmap (cartela view) showing frequency across the number universe."""
    p = get_palette(theme)
    sorted_df = table.sort_values("number").reset_index(drop=True)
    n = len(sorted_df)
    if n == 0:
        return _apply_theme(go.Figure(), title="Mapa de frequência", theme=theme, height=height)

    cols = 10 if n >= 20 else min(n, 5)
    if n == 25:
        cols = 5
    rows = math.ceil(n / cols)

    z = np.full((rows, cols), np.nan)
    text = [["" for _ in range(cols)] for _ in range(rows)]
    hover = [["" for _ in range(cols)] for _ in range(rows)]
    expected = float(sorted_df["expected"].iloc[0]) if "expected" in sorted_df.columns else 0.0

    for idx, (_, row) in enumerate(sorted_df.iterrows()):
        r, c = divmod(idx, cols)
        num = int(row["number"])
        cnt = int(row["count"])
        z[r, c] = cnt
        formatted = spec.numbers.format(num)
        text[r][c] = f"{formatted}<br>{cnt}"
        delta = cnt - expected
        hover[r][c] = (
            f"Dezena <b>{formatted}</b><br>"
            f"Ocorrências: <b>{cnt}</b><br>"
            f"Esperado: {expected:.1f} ({delta:+.1f})"
        )

    figure = go.Figure(
        data=[
            go.Heatmap(
                z=z,
                text=text,
                texttemplate="%{text}",
                textfont={"family": FONT_MONO, "size": 10, "color": p.text},
                customdata=hover,
                hovertemplate="%{customdata}<extra></extra>",
                colorscale=[
                    [0.0, p.heatmap_low],
                    [0.5, p.heatmap_mid],
                    [1.0, p.heatmap_high],
                ],
                xgap=3,
                ygap=3,
                showscale=True,
                colorbar={
                    "thickness": 10,
                    "len": 0.9,
                    "tickfont": {"family": FONT_MONO, "size": 10, "color": p.text_muted},
                    "outlinewidth": 0,
                },
            )
        ]
    )
    figure.update_xaxes(showticklabels=False, showline=False, ticks="")
    figure.update_yaxes(autorange="reversed", showticklabels=False, showgrid=False, ticks="")
    return _apply_theme(
        figure,
        title="Mapa de frequência por posição na cartela",
        theme=theme,
        height=max(height, rows * 44 + 70),
    )


def parity_figure(
    summary: pd.DataFrame,
    *,
    theme: ThemeMode = "dark",
    height: int = 320,
) -> go.Figure:
    """Distribution of even/odd splits."""
    p = get_palette(theme)
    frame = summary.copy()
    frame["split"] = (
        frame["evens"].astype(int).astype(str) + "/" + frame["odds"].astype(int).astype(str)
    )

    figure = go.Figure(
        data=[
            go.Bar(
                x=frame["split"],
                y=frame["percentage"],
                marker={"color": p.accent, "opacity": 0.88},
                customdata=frame["draws"].astype(int),
                text=frame["percentage"].map(lambda v: f"{v:.1f}%"),
                textposition="outside",
                textfont={"family": FONT_MONO, "size": 10, "color": p.text_secondary},
                hovertemplate=(
                    "Pares/Ímpares: <b>%{x}</b><br>"
                    "Percentual: <b>%{y:.2f}%</b><br>"
                    "Sorteios: %{customdata}<extra></extra>"
                ),
            )
        ]
    )
    figure.update_xaxes(type="category")
    return _apply_theme(
        figure,
        title="Distribuição de pares e ímpares",
        theme=theme,
        height=height,
        x_title="Pares / Ímpares",
        y_title="% dos sorteios",
    )


def bands_figure(
    summary: pd.DataFrame,
    *,
    theme: ThemeMode = "dark",
    height: int = 330,
) -> go.Figure:
    """Observed versus expected percentage share per numeric band."""
    p = get_palette(theme)
    figure = go.Figure(
        data=[
            go.Bar(
                name="Observado",
                x=summary["band"],
                y=summary["observed_percentage"],
                marker={"color": p.accent, "opacity": 0.9},
                hovertemplate="Faixa %{x}<br>Observado: <b>%{y:.2f}%</b><extra></extra>",
            ),
            go.Bar(
                name="Esperado",
                x=summary["band"],
                y=summary["expected_percentage"],
                marker={"color": p.chart_neutral, "opacity": 0.55},
                hovertemplate="Faixa %{x}<br>Esperado: <b>%{y:.2f}%</b><extra></extra>",
            ),
        ]
    )
    figure.update_layout(barmode="group")
    return _apply_theme(
        figure,
        title="Observado × esperado por faixa numérica",
        theme=theme,
        height=height,
        y_title="% dos números",
        show_legend=True,
    )


def sums_figure(
    distribution: pd.DataFrame,
    *,
    mean_sum: float | None = None,
    theme: ThemeMode = "dark",
    height: int = 320,
) -> go.Figure:
    """Histogram of the sum of drawn numbers."""
    p = get_palette(theme)
    frame = distribution.copy()
    frame["faixa"] = frame.apply(
        lambda row: f"{float(row['low']):.0f}–{float(row['high']):.0f}", axis=1
    )
    figure = go.Figure(
        data=[
            go.Bar(
                x=frame["faixa"],
                y=frame["draws"],
                marker={"color": p.info, "opacity": 0.85},
                hovertemplate="Soma %{x}<br>Sorteios: <b>%{y}</b><extra></extra>",
            )
        ]
    )
    title = "Distribuição das somas das dezenas"
    if mean_sum is not None:
        title += f" (média {mean_sum:.1f})"
    figure.update_xaxes(type="category")
    return _apply_theme(
        figure,
        title=title,
        theme=theme,
        height=height,
        x_title="Faixa de soma",
        y_title="Sorteios",
    )


def sums_boxplot_figure(
    sums: pd.DataFrame,
    *,
    theme: ThemeMode = "dark",
    height: int = 240,
) -> go.Figure:
    """Horizontal boxplot displaying median, quartiles and extremes of draw sums."""
    p = get_palette(theme)
    values = sums["sum"].astype(float).tolist() if "sum" in sums.columns else []
    figure = go.Figure(
        data=[
            go.Box(
                x=values,
                name="Somas",
                orientation="h",
                marker={"color": p.info, "size": 4, "opacity": 0.65},
                line={"color": p.accent, "width": 1.5},
                fillcolor=p.accent_soft,
                boxmean="sd",
                hovertemplate="Soma: <b>%{x}</b><extra></extra>",
            )
        ]
    )
    figure.update_yaxes(showticklabels=False, showgrid=False)
    return _apply_theme(
        figure,
        title="Dispersão das somas (mediana, quartis e extremos)",
        theme=theme,
        height=height,
        x_title="Soma das dezenas",
    )


def gaps_figure(
    delays: pd.DataFrame,
    spec: LotterySpec,
    *,
    mean_gap: float | None = None,
    theme: ThemeMode = "dark",
    height: int = 340,
) -> go.Figure:
    """Current delay (in draws) for every number in the universe."""
    p = get_palette(theme)
    ordered = delays.sort_values("number")
    labels = ordered["number"].astype(int).map(spec.numbers.format).tolist()
    values = ordered["draws_since_last"].astype(int).tolist()

    # Highlight only the top 10% most delayed subtly in warning amber.
    threshold = float(np.percentile(values, 90)) if values else 0.0
    colors = [p.warning if v >= threshold and v > 0 else p.chart_neutral for v in values]

    figure = go.Figure(
        data=[
            go.Bar(
                x=labels,
                y=values,
                marker={"color": colors, "opacity": 0.9},
                hovertemplate=(
                    "Dezena <b>%{x}</b><br>Atraso atual: <b>%{y} sorteios</b><extra></extra>"
                ),
            )
        ]
    )
    if mean_gap is not None and mean_gap > 0:
        figure.add_hline(
            y=mean_gap,
            line_dash="dash",
            line_width=1.4,
            line_color=p.info,
            annotation_text=f"Média {mean_gap:.1f}",
            annotation_position="top right",
            annotation_font={"family": FONT_MONO, "size": 10, "color": p.info},
        )
    step = max(1, spec.universe_size // 15)
    figure.update_xaxes(type="category", dtick=step)
    return _apply_theme(
        figure,
        title="Atraso atual por dezena (em sorteios)",
        theme=theme,
        height=height,
        y_title="Sorteios sem sair",
    )


def gaps_histogram_figure(
    delays: pd.DataFrame,
    *,
    theme: ThemeMode = "dark",
    height: int = 280,
) -> go.Figure:
    """Histogram of current delays across all numbers."""
    p = get_palette(theme)
    figure = go.Figure(
        data=[
            go.Histogram(
                x=delays["draws_since_last"].astype(int),
                nbinsx=15,
                marker={"color": p.warning, "opacity": 0.8},
                hovertemplate="Atraso %{x} sorteios<br>Dezenas: <b>%{y}</b><extra></extra>",
            )
        ]
    )
    return _apply_theme(
        figure,
        title="Distribuição dos atrasos atuais",
        theme=theme,
        height=height,
        x_title="Sorteios sem sair",
        y_title="Quantidade de dezenas",
    )


def delta_figure(
    comparison: pd.DataFrame,
    spec: LotterySpec | None = None,
    *,
    theme: ThemeMode = "dark",
    height: int = 340,
) -> go.Figure:
    """Diverging bar chart of percentage-point difference between two periods."""
    p = get_palette(theme)
    ordered = comparison.sort_values("number")
    if spec is not None:
        labels = ordered["number"].astype(int).map(spec.numbers.format).tolist()
    else:
        labels = ordered["number"].astype(int).astype(str).tolist()
    deltas = ordered["delta_pct"].astype(float).tolist()
    colors = [p.accent if val >= 0 else p.danger for val in deltas]

    figure = go.Figure(
        data=[
            go.Bar(
                x=labels,
                y=deltas,
                marker={"color": colors, "opacity": 0.88},
                customdata=list(
                    zip(
                        ordered["before_pct"].astype(float),
                        ordered["after_pct"].astype(float),
                        strict=True,
                    )
                ),
                hovertemplate=(
                    "Dezena <b>%{x}</b><br>"
                    "Variação: <b>%{y:+.2f} p.p.</b><br>"
                    "Antes: %{customdata[0]:.2f}% · Depois: %{customdata[1]:.2f}%<extra></extra>"
                ),
            )
        ]
    )
    figure.add_hline(y=0, line_color=p.border, line_width=1.2)
    step = max(1, len(labels) // 15)
    figure.update_xaxes(type="category", dtick=step)
    return _apply_theme(
        figure,
        title="Variação da frequência entre períodos (p.p.)",
        theme=theme,
        height=height,
        y_title="Delta (p.p.)",
    )


def repeats_series_figure(
    repeats: pd.DataFrame,
    *,
    mean_repeats: float | None = None,
    theme: ThemeMode = "dark",
    height: int = 300,
) -> go.Figure:
    """Time series of repeated numbers relative to the previous contest."""
    p = get_palette(theme)
    tail = repeats.tail(120)
    figure = go.Figure(
        data=[
            go.Scatter(
                x=tail["contest"].astype(int),
                y=tail["repeated"].astype(int),
                mode="lines+markers",
                line={"color": p.accent, "width": 1.6},
                marker={"size": 4, "color": p.accent},
                hovertemplate="Concurso <b>%{x}</b><br>Repetidas: <b>%{y}</b><extra></extra>",
            )
        ]
    )
    if mean_repeats is not None:
        figure.add_hline(
            y=mean_repeats,
            line_dash="dash",
            line_width=1.3,
            line_color=p.chart_neutral,
            annotation_text=f"Média {mean_repeats:.2f}",
            annotation_position="top right",
            annotation_font={"family": FONT_MONO, "size": 10, "color": p.text_secondary},
        )
    return _apply_theme(
        figure,
        title="Repetições do concurso anterior (últimos 120 sorteios)",
        theme=theme,
        height=height,
        x_title="Concurso",
        y_title="Dezenas repetidas",
    )


def cooccurrence_heatmap_figure(
    frame: pd.DataFrame,
    spec: LotterySpec,
    *,
    max_numbers: int = 16,
    theme: ThemeMode = "dark",
    height: int = 440,
) -> go.Figure:
    """Co-occurrence matrix heatmap for the most frequent numbers in the slice.

    Computed directly from actual draws; skips positional (column) lotteries
    where unordered co-occurrence does not apply.
    """
    p = get_palette(theme)
    if frame.empty or spec.numbers.order is NumberOrder.COLUMN:
        return _apply_theme(go.Figure(), title="Matriz de coocorrência", theme=theme, height=height)

    sequences = draw_sequence(frame)
    top_nums = (
        frame["number"].value_counts().head(max_numbers).index.astype(int).sort_values().tolist()
    )
    idx_map = {num: i for i, num in enumerate(top_nums)}
    k = len(top_nums)
    matrix = np.zeros((k, k), dtype=int)

    for nums in sequences.values():
        present = [idx_map[n] for n in nums if n in idx_map]
        for i in present:
            for j in present:
                matrix[i, j] += 1

    # Mask diagonal so pairwise co-occurrence color range stays informative.
    z = matrix.astype(float)
    np.fill_diagonal(z, np.nan)
    labels = [spec.numbers.format(n) for n in top_nums]

    figure = go.Figure(
        data=[
            go.Heatmap(
                z=z,
                x=labels,
                y=labels,
                colorscale=[
                    [0.0, p.heatmap_low],
                    [0.5, p.heatmap_mid],
                    [1.0, p.heatmap_high],
                ],
                xgap=2,
                ygap=2,
                hovertemplate=(
                    "Par <b>%{x} & %{y}</b><br>Coocorrências: <b>%{z:.0f}</b><extra></extra>"
                ),
                colorbar={
                    "thickness": 10,
                    "len": 0.9,
                    "tickfont": {"family": FONT_MONO, "size": 10, "color": p.text_muted},
                    "outlinewidth": 0,
                },
            )
        ]
    )
    figure.update_xaxes(type="category", showline=False, ticks="")
    figure.update_yaxes(type="category", autorange="reversed", showgrid=False, ticks="")
    return _apply_theme(
        figure,
        title=f"Coocorrência entre as {k} dezenas mais frequentes",
        theme=theme,
        height=height,
    )


def backtest_cumulative_figure(
    results: dict[str, BacktestResult],
    expected_hits: float,
    *,
    theme: ThemeMode = "dark",
    height: int = 360,
) -> go.Figure:
    """Running average hits per model across the walk-forward test window."""
    p = get_palette(theme)
    palette_seq = [p.chart_neutral, p.accent, p.info, p.warning, p.danger]
    figure = go.Figure()

    for idx, (name, res) in enumerate(results.items()):
        if not res.hits:
            continue
        arr = np.asarray(res.hits, dtype=np.float64)
        running_mean = np.cumsum(arr) / np.arange(1, len(arr) + 1)
        color = palette_seq[idx % len(palette_seq)]
        dash = "dot" if name == "random" else "solid"
        figure.add_trace(
            go.Scatter(
                x=list(res.contests),
                y=running_mean,
                mode="lines",
                name=name,
                line={"color": color, "width": 1.8, "dash": dash},
                hovertemplate=(
                    f"<b>{name}</b><br>"
                    "Concurso: %{x}<br>"
                    "Média acumulada: <b>%{y:.3f}</b><extra></extra>"
                ),
            )
        )

    figure.add_hline(
        y=expected_hits,
        line_dash="dash",
        line_width=1.4,
        line_color=p.text_muted,
        annotation_text=f"Teórico {expected_hits:.3f}",
        annotation_position="top left",
        annotation_yshift=4,
        annotation_font={"family": FONT_MONO, "size": 10, "color": p.text_secondary},
    )
    return _apply_theme(
        figure,
        title="Média acumulada de acertos (walk-forward)",
        theme=theme,
        height=height + 36,
        x_title="Concurso testado",
        y_title="Acertos médios",
        show_legend=True,
    )


__all__ = [
    "backtest_cumulative_figure",
    "bands_figure",
    "chart_config",
    "cooccurrence_heatmap_figure",
    "delta_figure",
    "frequency_figure",
    "frequency_heatmap_figure",
    "gaps_figure",
    "gaps_histogram_figure",
    "parity_figure",
    "repeats_series_figure",
    "sums_boxplot_figure",
    "sums_figure",
]
