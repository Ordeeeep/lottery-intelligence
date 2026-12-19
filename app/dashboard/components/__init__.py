"""Modular UI components for the Lottery Intelligence dashboard."""

from __future__ import annotations

from .charts import (
    backtest_cumulative_figure,
    bands_figure,
    chart_config,
    cooccurrence_heatmap_figure,
    delta_figure,
    frequency_figure,
    frequency_heatmap_figure,
    gaps_figure,
    gaps_histogram_figure,
    parity_figure,
    repeats_series_figure,
    sums_boxplot_figure,
    sums_figure,
)
from .filters import window_selector
from .header import render_topbar
from .lottery_numbers import latest_result_bar, number_tiles_html, rank_bar_list
from .metrics import KpiItem, kpi_strip, metric_row
from .notifications import badge_html, disclaimer_banner, empty_state, section_header
from .sidebar import render_sidebar
from .tables import csv_download_button, paginate_frame, show_table

__all__ = [
    "KpiItem",
    "backtest_cumulative_figure",
    "badge_html",
    "bands_figure",
    "chart_config",
    "cooccurrence_heatmap_figure",
    "csv_download_button",
    "delta_figure",
    "disclaimer_banner",
    "empty_state",
    "frequency_figure",
    "frequency_heatmap_figure",
    "gaps_figure",
    "gaps_histogram_figure",
    "kpi_strip",
    "latest_result_bar",
    "metric_row",
    "number_tiles_html",
    "paginate_frame",
    "parity_figure",
    "rank_bar_list",
    "render_sidebar",
    "render_topbar",
    "repeats_series_figure",
    "section_header",
    "show_table",
    "sums_boxplot_figure",
    "sums_figure",
    "window_selector",
]
