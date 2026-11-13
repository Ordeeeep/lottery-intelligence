"""Overview page: period, headline numbers and the latest draws."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components import metric_row, show_table
from lottery_intelligence.analytics.reports import LotteryReport
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.statistics.frames import draw_sequence


def render(*, spec: LotterySpec, frame: pd.DataFrame, report: LotteryReport) -> None:
    """Render the overview."""
    st.subheader(f"{spec.name} — visão geral")
    st.caption(
        f"Concursos {report.first_contest}–{report.last_contest} · "
        f"{report.first_date:%d/%m/%Y} a {report.last_date:%d/%m/%Y}"
    )

    metric_row(
        [
            ("Sorteios analisados", f"{report.draws:,}".replace(",", "."), None),
            ("Dezenas por sorteio", str(spec.draw_size), None),
            ("Soma média", f"{report.sums['mean']:.0f}", "Média da soma das dezenas por sorteio"),
            (
                "Repetição média",
                f"{report.repeats['mean']:.2f}",
                "Dezenas que repetem do concurso anterior",
            ),
        ]
    )

    st.markdown("#### Últimos 10 concursos")
    sequences = draw_sequence(frame)
    recent = sorted(sequences)[-10:][::-1]
    rows = [
        {
            "Concurso": contest,
            "Dezenas": spec.format_numbers(sequences[(contest, draw_index)]),
            "Soma": sum(sequences[(contest, draw_index)]),
        }
        for contest, draw_index in recent
    ]
    show_table(
        pd.DataFrame(rows),
        column_config={
            "Concurso": st.column_config.NumberColumn("Concurso", width="small", format="%d"),
            "Dezenas": st.column_config.TextColumn("Dezenas", width="large"),
            "Soma": st.column_config.NumberColumn("Soma", width="small"),
        },
    )

    st.markdown("#### Leitura rápida")
    st.markdown(
        f"- **{report.top.iloc[0]['count']:.0f}** foi a maior frequência; "
        f"**{report.bottom.iloc[0]['count']:.0f}** a menor, "
        f"num universo de {spec.universe_size} dezenas."
        f"\n- **{report.expected.significant}** dezena(s) fora da faixa esperada — "
        f"com ~{report.expected.expected_false_positives:.1f} falsos positivos esperados por azar."
        f"\n- Nada disso antecipa o próximo sorteio."
    )
