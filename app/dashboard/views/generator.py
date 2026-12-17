"""Generator page: create tickets, store them and check them against history."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components import show_table
from app.dashboard.data import load_tickets, save_tickets
from lottery_intelligence.analytics.hits import evaluate_tickets
from lottery_intelligence.analytics.reports import LotteryReport
from lottery_intelligence.database.repositories import TicketRecord
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.exceptions import LotteryIntelligenceError
from lottery_intelligence.generators.base import (
    DISCLAIMER,
    GenerationRequest,
    GenerationResult,
    TicketConstraints,
    ticket_stats,
)
from lottery_intelligence.generators.strategies import available_strategies, build_strategy
from lottery_intelligence.settings import get_settings


def render(*, spec: LotterySpec, frame: pd.DataFrame, report: LotteryReport) -> None:
    """Render the generator and the saved tickets."""
    st.subheader("Gerar jogos")
    if st.session_state.get("_public"):
        st.caption("Últimos 20 jogos por modalidade. Ao recarregar a página, eles serão apagados.")
    st.info(DISCLAIMER, icon="🎲")

    with st.form("generator"):
        columns = st.columns(3)
        strategy = columns[0].selectbox("Estratégia", available_strategies())
        count = columns[1].number_input("Quantidade", min_value=1, max_value=50, value=5, step=1)
        seed = columns[2].number_input(
            "Semente (0 = aleatória)", min_value=0, max_value=2**31 - 1, value=0, step=1
        )
        distinct = False
        if not spec.numbers.unique:
            distinct = st.checkbox("Sem repetir dígitos no mesmo jogo", value=True)
            st.caption("O Super Sete permite dígitos iguais em colunas diferentes.")
        with st.expander("Restrições"):
            require = st.text_input("Incluir dezenas (ex.: 5,10)", "")
            exclude = st.text_input("Evitar dezenas (ex.: 1,2)", "")
            left, right = st.columns(2)
            sum_min = left.number_input(
                "Soma mínima (0 = sem limite)", min_value=0, value=0, step=1
            )
            sum_max = right.number_input(
                "Soma máxima (0 = sem limite)", min_value=0, value=0, step=1
            )
        submitted = st.form_submit_button("Gerar e salvar")

    if submitted:
        _generate(
            spec=spec,
            report=report,
            strategy=strategy,
            count=int(count),
            seed=int(seed),
            distinct=distinct,
            require=require,
            exclude=exclude,
            sum_min=int(sum_min),
            sum_max=int(sum_max),
        )

    st.divider()
    st.markdown("#### Jogos salvos")
    _render_saved(spec, frame)


def _generate(
    *,
    spec: LotterySpec,
    report: LotteryReport,
    strategy: str,
    count: int,
    seed: int,
    distinct: bool,
    require: str,
    exclude: str,
    sum_min: int,
    sum_max: int,
) -> None:
    try:
        constraints = TicketConstraints(
            distinct=distinct,
            required=_parse_numbers(require),
            excluded=_parse_numbers(exclude),
            sum_min=sum_min or None,
            sum_max=sum_max or None,
        )
        frequencies = _frequencies(report) if strategy == "frequency" else None
        result = build_strategy(strategy, spec, frequencies=frequencies).generate(
            GenerationRequest(count=count, seed=seed or None, constraints=constraints)
        )
        saved = _persist(spec, result)
    except (LotteryIntelligenceError, ValueError) as error:
        st.error(str(error))
        return

    st.success(
        f"{saved} jogo(s) gerado(s) e salvo(s) "
        f"(semente: {result.seed if result.seed is not None else 'aleatória'})."
    )
    show_table(_tickets_table(result, spec))


def _persist(spec: LotterySpec, result: GenerationResult) -> int:
    records = [
        TicketRecord(
            lottery=spec.slug,
            strategy=result.strategy,
            numbers=ticket.numbers,
            seed=result.seed,
        )
        for ticket in result.tickets
    ]
    if st.session_state.get("_public"):
        key = f"_tickets_{spec.slug}"
        st.session_state[key] = (records + st.session_state.get(key, []))[:20]
        return len(records)
    return save_tickets(get_settings().database_url, records)


def _render_saved(spec: LotterySpec, frame: pd.DataFrame) -> None:
    if st.session_state.get("_public"):
        records = st.session_state.get(f"_tickets_{spec.slug}", [])
    else:
        records = load_tickets(get_settings().database_url, spec.slug, limit=20)
    if not records:
        st.caption("Nenhum jogo salvo ainda para esta modalidade.")
        return

    show_table(
        pd.DataFrame(
            [
                {
                    "Jogo": spec.format_numbers(record.numbers),
                    "Estratégia": record.strategy,
                    "Semente": record.seed if record.seed is not None else "—",
                }
                for record in records
            ]
        )
    )

    evaluation = evaluate_tickets([record.numbers for record in records], frame, spec)
    evaluation["Jogo"] = [spec.format_numbers(record.numbers) for record in records]
    show_table(
        evaluation.rename(
            columns={
                "best_hits": "Melhor acerto",
                "best_contest": "Concurso",
                "prize": "Premiado",
            }
        )[["Jogo", "Melhor acerto", "Concurso", "Premiado"]]
    )
    st.caption(
        "Conferência retroativa contra o histórico carregado: descreve o passado, "
        "não prevê o próximo sorteio."
    )


def _tickets_table(result: GenerationResult, spec: LotterySpec) -> pd.DataFrame:
    rows = []
    for index, ticket in enumerate(result.tickets, start=1):
        stats = ticket_stats(ticket.numbers, spec)
        rows.append(
            {
                "#": index,
                "Jogo": ticket.as_text(spec),
                "Soma": stats.total,
                "Pares": stats.evens,
                "Ímpares": stats.odds,
                "Faixas": stats.distinct_bands,
            }
        )
    return pd.DataFrame(rows)


def _frequencies(report: LotteryReport) -> dict[int, int]:
    return {
        int(record["number"]): int(record["count"])
        for record in report.frequency.to_dict("records")
    }


def _parse_numbers(text: str) -> frozenset[int]:
    if not text.strip():
        return frozenset()
    return frozenset(int(part) for part in text.replace(" ", "").split(",") if part)
