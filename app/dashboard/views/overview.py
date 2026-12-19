"""Overview page: high-density executive dashboard with 12-col asymmetric layout."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.dashboard.components import (
    KpiItem,
    bands_figure,
    chart_config,
    csv_download_button,
    frequency_figure,
    kpi_strip,
    latest_result_bar,
    paginate_frame,
    parity_figure,
    rank_bar_list,
    section_header,
    show_table,
)
from app.dashboard.data import format_br_float, format_br_int
from app.dashboard.state import get_rows_per_page, get_theme
from app.dashboard.styles.tokens import get_palette, modality_accent
from lottery_intelligence.analytics.reports import LotteryReport
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.statistics.frames import draw_sequence


def render(*, spec: LotterySpec, frame: pd.DataFrame, report: LotteryReport) -> None:
    """Render the main statistical overview."""
    theme = get_theme()
    p = get_palette(theme)
    accent = modality_accent(spec.slug, theme)

    # Section 1 — Compact KPI strip
    period_str = (
        f"{report.first_date:%d/%m/%Y} – {report.last_date:%d/%m/%Y}"
        if report.first_date and report.last_date
        else "—"
    )
    last_date_str = f"{report.last_date:%d/%m/%Y}" if report.last_date else "—"
    outcome_str = (
        f"1 em {format_br_int(spec.outcome_space)}"
        if spec.outcome_space < 10**12
        else "Combinatório"
    )

    # Section 2 — Latest draw result (flat typographic tiles)
    sequences = draw_sequence(frame)
    date_lookup = _draw_dates(frame)
    ordered_keys = sorted(sequences)
    if ordered_keys:
        latest_key = ordered_keys[-1]
        latest_numbers = sequences[latest_key]
        repeat_count: int | None = None
        if len(ordered_keys) >= 2:
            prev_numbers = sequences[ordered_keys[-2]]
            repeat_count = len(set(latest_numbers) & set(prev_numbers))
        latest_result_bar(
            spec=spec,
            contest=latest_key[0],
            draw_date_str=date_lookup.get(latest_key, last_date_str),
            numbers=latest_numbers,
            repeat_count=repeat_count,
        )

    kpi_strip(
        [
            KpiItem(
                label="Concursos analisados",
                value=format_br_int(report.draws),
                sub=period_str,
                help_text="Total de sorteios considerados na janela selecionada.",
            ),
            KpiItem(
                label="Soma média",
                value=format_br_float(report.sums["mean"], 1),
                sub=f"Mín {report.sums['min']:.0f} · Máx {report.sums['max']:.0f}",
                help_text="Média aritmética da soma das dezenas sorteadas.",
            ),
            KpiItem(
                label="Repetição média",
                value=format_br_float(report.repeats["mean"], 2),
                sub=f"{format_br_float(report.repeats['zero_percentage'], 1)}% sem repetir",
                help_text="Média de dezenas repetidas em relação ao concurso anterior.",
            ),
            KpiItem(
                label="Aposta simples",
                value=f"{spec.draw_size}/{spec.universe_size}",
                sub=outcome_str,
                help_text="Quantidade sorteada sobre o universo total da modalidade.",
            ),
        ]
    )

    # Section 3 — Asymmetric 12-column statistical overview (8 + 4)
    left, right = st.columns([2, 1], gap="medium")
    with left:
        section_header("Frequência das dezenas", "Linha tracejada = média teórica")
        st.plotly_chart(
            frequency_figure(report.frequency, spec, theme=theme, height=340),
            width="stretch",
            theme=None,
            config=chart_config(),
            key=f"ov_freq_{spec.slug}_{theme}",
        )

    with right:
        section_header("Ranking de dezenas", "5 primeiras")
        freq_tab, cold_tab, gap_tab = st.tabs(["Mais", "Menos", "Atrasadas"])
        with freq_tab:
            top5 = report.top.head(5)
            max_cnt = float(top5["count"].max()) if not top5.empty else 1.0
            rank_bar_list(
                [
                    (
                        spec.numbers.format(int(row["number"])),
                        float(row["count"]) / max(max_cnt, 1.0),
                        f"{format_br_int(row['count'])} · {format_br_float(row['percentage'], 1)}%",
                    )
                    for _, row in top5.iterrows()
                ],
                color=accent,
            )
        with cold_tab:
            bot5 = report.bottom.head(5)
            max_bot = float(bot5["count"].max()) if not bot5.empty else 1.0
            rank_bar_list(
                [
                    (
                        spec.numbers.format(int(row["number"])),
                        float(row["count"]) / max(max_bot, 1.0),
                        f"{format_br_int(row['count'])} · {format_br_float(row['percentage'], 1)}%",
                    )
                    for _, row in bot5.iterrows()
                ],
                color=p.chart_neutral,
            )
        with gap_tab:
            del5 = report.gaps.head(5)
            max_gap = float(del5["draws_since_last"].max()) if not del5.empty else 1.0
            rank_bar_list(
                [
                    (
                        spec.numbers.format(int(row["number"])),
                        float(row["draws_since_last"]) / max(max_gap, 1.0),
                        f"{int(row['draws_since_last'])} sort.",
                    )
                    for _, row in del5.iterrows()
                ],
                color=p.warning,
            )

        st.markdown(
            f"""
            <ul class="li-note-list" style="margin-top:0.85rem;">
              <li class="li-note-item">
                Amplitude de frequência: <strong>{report.bottom.iloc[0]["count"]:.0f}</strong> a
                <strong>{report.top.iloc[0]["count"]:.0f}</strong> ocorrências.
              </li>
              <li class="li-note-item">
                Desvios significativos (Bonferroni): <strong>{report.expected.significant}</strong>
                (esperados por acaso: ~{report.expected.expected_false_positives:.1f}).
              </li>
            </ul>
            """,
            unsafe_allow_html=True,
        )

    # Secondary visual row: Parity + Bands side by side
    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    col_parity, col_bands = st.columns([5, 7], gap="medium")
    with col_parity:
        section_header("Paridade", "Divisão entre pares e ímpares")
        st.plotly_chart(
            parity_figure(report.parity, theme=theme, height=285),
            width="stretch",
            theme=None,
            config=chart_config(),
            key=f"ov_parity_{spec.slug}_{theme}",
        )
    with col_bands:
        section_header("Faixas numéricas", "Proporção observada vs. teórica")
        st.plotly_chart(
            bands_figure(report.bands, theme=theme, height=285),
            width="stretch",
            theme=None,
            config=chart_config(),
            key=f"ov_bands_{spec.slug}_{theme}",
        )

    # Section 4 — Searchable, sortable, paginated history with CSV export
    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    section_header(
        "Histórico de concursos", f"{format_br_int(len(ordered_keys))} registros no recorte"
    )

    f_col1, f_col2, f_col3 = st.columns([2.1, 1.15, 1.15], vertical_alignment="center")
    query = f_col1.text_input(
        "Buscar concurso ou dezena",
        placeholder="Buscar concurso, data ou dezena",
        key="li_overview_search",
        label_visibility="collapsed",
    ).strip()
    sort_order = f_col2.selectbox(
        "Ordenação",
        ["Mais recentes", "Mais antigos", "Maior soma", "Menor soma"],
        key="li_overview_sort",
        label_visibility="collapsed",
    )

    rows = [
        {
            "Concurso": contest,
            "Data": date_lookup.get((contest, draw_index), "—"),
            "Dezenas": spec.format_numbers(sequences[(contest, draw_index)]),
            "Soma": sum(sequences[(contest, draw_index)]),
            "Pares": sum(1 for n in sequences[(contest, draw_index)] if n % 2 == 0),
            "Ímpares": sum(1 for n in sequences[(contest, draw_index)] if n % 2 != 0),
        }
        for contest, draw_index in ordered_keys
    ]
    history_df = pd.DataFrame(rows)

    if query:
        mask = (
            history_df["Concurso"].astype(str).str.contains(query, na=False, regex=False)
            | history_df["Dezenas"].str.contains(query, na=False, regex=False)
            | history_df["Data"].str.contains(query, na=False, regex=False)
        )
        history_df = history_df[mask]

    if sort_order == "Mais recentes":
        history_df = history_df.sort_values("Concurso", ascending=False)
    elif sort_order == "Mais antigos":
        history_df = history_df.sort_values("Concurso", ascending=True)
    elif sort_order == "Maior soma":
        history_df = history_df.sort_values("Soma", ascending=False)
    else:
        history_df = history_df.sort_values("Soma", ascending=True)

    with f_col3:
        csv_download_button(
            history_df,
            filename=f"{spec.slug}-historico.csv",
            label="Exportar CSV",
            key="li_overview_export",
        )

    selection = (spec.slug, report.draws, query, sort_order, get_rows_per_page())
    if st.session_state.get("li_history_filter") != selection:
        st.session_state["li_history_filter"] = selection
        st.session_state[f"li_ov_hist_{spec.slug}_page"] = 1
    page_df = paginate_frame(
        history_df,
        page_size=get_rows_per_page(),
        key_prefix=f"li_ov_hist_{spec.slug}",
    )
    show_table(
        page_df,
        column_config={
            "Concurso": st.column_config.NumberColumn("Concurso", width="small", format="%d"),
            "Data": st.column_config.TextColumn("Data", width="small"),
            "Dezenas": st.column_config.TextColumn("Dezenas", width="large"),
            "Soma": st.column_config.NumberColumn("Soma", width="small"),
            "Pares": st.column_config.NumberColumn("Pares", width="small"),
            "Ímpares": st.column_config.NumberColumn("Ímpares", width="small"),
        },
    )


def _draw_dates(frame: pd.DataFrame) -> dict[tuple[int, int], str]:
    dedup = frame[["contest", "draw_index", "draw_date"]].drop_duplicates(
        subset=["contest", "draw_index"]
    )
    return {
        (int(contest), int(index)): pd.Timestamp(date).strftime("%d/%m/%Y")
        for contest, index, date in dedup.itertuples(index=False, name=None)
    }
