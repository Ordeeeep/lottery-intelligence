"""Generator page: two-column studio with generation, strategy compare and checker."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from app.dashboard.components import (
    KpiItem,
    badge_html,
    csv_download_button,
    empty_state,
    kpi_strip,
    number_tiles_html,
    section_header,
    show_table,
)
from app.dashboard.data import load_tickets, save_tickets
from lottery_intelligence.analytics.hits import evaluate_tickets
from lottery_intelligence.analytics.reports import LotteryReport
from lottery_intelligence.database.repositories import TicketRecord
from lottery_intelligence.domain.spec import LotterySpec, NumberOrder
from lottery_intelligence.exceptions import LotteryIntelligenceError
from lottery_intelligence.generators.base import (
    DISCLAIMER,
    GenerationRequest,
    GenerationResult,
    TicketConstraints,
    ticket_stats,
)
from lottery_intelligence.generators.compare import compare_strategies
from lottery_intelligence.generators.strategies import (
    available_strategies,
    build_strategy,
    strategy_descriptions,
)
from lottery_intelligence.settings import get_settings

STRATEGY_LABELS: dict[str, str] = {
    "random": "Aleatória (referência)",
    "frequency": "Frequência histórica",
    "balanced": "Paridade equilibrada",
    "spread": "Distribuição por faixas",
    "sum": "Soma controlada",
    "anticluster": "Anti-concentração",
    "custom": "Personalizada",
}


def render(*, spec: LotterySpec, frame: pd.DataFrame, report: LotteryReport) -> None:
    """Render the ticket generator, saved history, checker and strategy comparison."""
    tab_gen, tab_check, tab_compare = st.tabs(
        ["Gerador de jogos", "Jogos salvos e conferência", "Comparar estratégias"]
    )

    with tab_gen:
        _render_generator_studio(spec=spec, frame=frame, report=report)

    with tab_check:
        _render_checker_and_saved(spec=spec, frame=frame)

    with tab_compare:
        _render_strategy_comparison(spec=spec, report=report)


def _render_generator_studio(
    *,
    spec: LotterySpec,
    frame: pd.DataFrame,
    report: LotteryReport,
) -> None:
    """Two-column configuration + results experience."""
    st.caption(DISCLAIMER)
    cfg_col, res_col = st.columns([5, 7], gap="large")

    descriptions = strategy_descriptions()
    strategies = available_strategies()
    universe = list(spec.numbers.span)
    is_column = spec.numbers.order is NumberOrder.COLUMN

    with cfg_col:
        section_header("Configuração", f"{spec.name} · {spec.pick_size} dezenas")
        with st.form("li_generator_form"):
            strategy = st.selectbox(
                "Estratégia estatística",
                strategies,
                format_func=lambda name: STRATEGY_LABELS.get(name, name),
            )
            st.caption(descriptions.get(strategy, ""))

            c1, c2 = st.columns(2)
            count = c1.number_input(
                "Quantidade de jogos",
                min_value=1,
                max_value=50,
                value=5,
                step=1,
            )
            seed = c2.number_input(
                "Semente (0 = aleatória)",
                min_value=0,
                max_value=2**31 - 1,
                value=0,
                step=1,
            )

            distinct = False
            if is_column:
                distinct = st.checkbox("Sem repetir dígitos no mesmo jogo", value=True)
                st.caption("O Super Sete permite dígitos iguais em colunas diferentes.")
            fixed_nums: list[int] = []
            excluded_nums: list[int] = []
            if not is_column:
                fixed_nums = st.multiselect(
                    "Dezenas fixas (obrigatórias)",
                    options=universe,
                    format_func=spec.numbers.format,
                    max_selections=spec.pick_size,
                    placeholder="Selecionar dezenas fixas...",
                )
                excluded_nums = st.multiselect(
                    "Dezenas excluídas",
                    options=universe,
                    format_func=spec.numbers.format,
                    placeholder="Selecionar dezenas excluídas...",
                )

            with st.expander("Filtros avançados", expanded=is_column):
                if is_column:
                    require_txt = st.text_input("Dígitos obrigatórios (ex.: 2,7)", "")
                    exclude_txt = st.text_input("Dígitos excluídos (ex.: 0,9)", "")
                else:
                    require_txt = ""
                    exclude_txt = ""
                s1, s2 = st.columns(2)
                sum_min = s1.number_input("Soma mínima (0 = livre)", min_value=0, value=0, step=1)
                sum_max = s2.number_input("Soma máxima (0 = livre)", min_value=0, value=0, step=1)

            persist = st.checkbox(
                "Guardar nesta sessão (até 50 jogos)"
                if st.session_state.get("_public")
                else "Salvar jogos no histórico do banco",
                value=True,
            )
            submitted = st.form_submit_button(
                "Gerar jogos",
                type="primary",
                width="stretch",
            )

        if submitted:
            try:
                required = frozenset(fixed_nums) | _parse_numbers(require_txt)
                excluded = frozenset(excluded_nums) | _parse_numbers(exclude_txt)
            except ValueError:
                st.error("Use apenas números separados por espaços ou vírgulas.")
                return
            _execute_generation(
                spec=spec,
                report=report,
                strategy=strategy,
                count=int(count),
                seed=int(seed),
                required=required,
                excluded=excluded,
                sum_min=int(sum_min),
                sum_max=int(sum_max),
                persist=persist,
                distinct=distinct,
            )

    with res_col:
        section_header("Resultados gerados", "Conferência de duplicidade e estatísticas")
        state_key = f"li_last_gen_{spec.slug}"
        stored = st.session_state.get(state_key)
        if stored is None:
            empty_state(
                "Nenhum jogo gerado nesta sessão",
                "Configure a estratégia e a quantidade ao lado para gerar "
                "combinações válidas e auditáveis.",
            )
            return

        result: GenerationResult = stored["result"]
        saved_count: int = stored["saved"]
        _render_generation_results(result=result, saved_count=saved_count, spec=spec)


def _execute_generation(
    *,
    spec: LotterySpec,
    report: LotteryReport,
    strategy: str,
    count: int,
    seed: int,
    distinct: bool,
    required: frozenset[int],
    excluded: frozenset[int],
    sum_min: int,
    sum_max: int,
    persist: bool,
) -> None:
    try:
        constraints = TicketConstraints(
            distinct=distinct,
            required=required,
            excluded=excluded,
            sum_min=sum_min or None,
            sum_max=sum_max or None,
        )
        frequencies = _frequencies(report) if strategy == "frequency" else None
        result = build_strategy(strategy, spec, frequencies=frequencies).generate(
            GenerationRequest(count=count, seed=seed or None, constraints=constraints)
        )
        saved = _persist(spec, result) if persist else 0
    except (LotteryIntelligenceError, ValueError) as error:
        st.error(str(error))
        return

    st.session_state[f"li_last_gen_{spec.slug}"] = {"result": result, "saved": saved}
    if persist:
        st.success(
            f"{saved} jogo(s) gerado(s) e salvo(s) "
            f"(semente: {result.seed if result.seed is not None else 'aleatória'})."
        )
    else:
        st.success(f"{len(result.tickets)} jogo(s) gerado(s) (não persistidos).")


def _render_generation_results(
    *,
    result: GenerationResult,
    saved_count: int,
    spec: LotterySpec,
) -> None:
    tickets = result.tickets
    unique_count = len({t.numbers for t in tickets})
    has_dups = unique_count != len(tickets)
    stats_list = result.stats()
    avg_sum = sum(s.total for s in stats_list) / len(stats_list) if stats_list else 0.0
    avg_even = sum(s.evens for s in stats_list) / len(stats_list) if stats_list else 0.0

    kpi_strip(
        [
            KpiItem(label="Jogos", value=str(len(tickets)), sub=f"{saved_count} salvos"),
            KpiItem(
                label="Únicos",
                value=f"{unique_count}/{len(tickets)}",
                sub="Sem duplicatas" if not has_dups else "Duplicatas detectadas",
                tone="accent" if not has_dups else "warn",
            ),
            KpiItem(label="Soma média", value=f"{avg_sum:.1f}"),
            KpiItem(label="Pares médios", value=f"{avg_even:.1f}"),
        ]
    )

    dup_badge = (
        badge_html("Nenhuma combinação duplicada", "ok")
        if not has_dups
        else badge_html("Existem combinações duplicadas", "warn")
    )
    strat_badge = badge_html(STRATEGY_LABELS.get(result.strategy, result.strategy), "info")
    seed_badge = badge_html(
        f"Semente: {result.seed if result.seed is not None else 'aleatória'}", "neutral"
    )
    st.markdown(
        f'<div style="display:flex;gap:0.45rem;flex-wrap:wrap;margin-bottom:0.75rem;">'
        f"{strat_badge}{dup_badge}{seed_badge}</div>",
        unsafe_allow_html=True,
    )

    rows_html = []
    export_rows = []
    copy_lines = []
    for index, ticket in enumerate(tickets, start=1):
        stats = ticket_stats(ticket.numbers, spec)
        text = ticket.as_text(spec)
        copy_lines.append(f"Jogo {index:02d}: {text}")
        export_rows.append(
            {
                "#": index,
                "Jogo": text,
                "Estratégia": result.strategy,
                "Soma": stats.total,
                "Pares": stats.evens,
                "Ímpares": stats.odds,
                "Faixas": stats.distinct_bands,
            }
        )
        rows_html.append(
            f'<div class="li-ticket-row">'
            f'<div class="li-ticket-left">'
            f'<span class="li-ticket-idx">{index:02d}</span>'
            f"{number_tiles_html(ticket.numbers, spec, compact=True)}"
            f"</div>"
            f'<div class="li-ticket-meta">'
            f"<span>Σ {stats.total}</span>"
            f"<span>{stats.evens}P/{stats.odds}Í</span>"
            f"<span>{stats.distinct_bands} fx</span>"
            f"</div>"
            f"</div>"
        )

    st.markdown(f'<div class="li-ticket-list">{"".join(rows_html)}</div>', unsafe_allow_html=True)

    export_df = pd.DataFrame(export_rows)
    a1, a2 = st.columns([1.2, 2.5], vertical_alignment="center")
    with a1:
        csv_download_button(
            export_df,
            filename=f"{spec.slug}-jogos-{result.strategy}.csv",
            label="Exportar CSV",
            key=f"li_gen_export_{spec.slug}",
        )
    with a2.expander("Copiar todos os jogos"):
        st.code("\n".join(copy_lines), language="text")


def _render_checker_and_saved(*, spec: LotterySpec, frame: pd.DataFrame) -> None:
    """Manual ticket checker + persisted tickets evaluated retroactively."""
    section_header("Conferir um jogo contra o histórico", spec.name)
    with st.form("li_manual_check_form"):
        raw_input = st.text_input(
            f"Digite {spec.pick_size} dezenas separadas por vírgula ou espaço",
            placeholder="Ex.: 04, 11, 23, 35, 42, 58",
        )
        check_btn = st.form_submit_button("Conferir no histórico", type="secondary")

    if check_btn:
        try:
            numbers = _parse_list_numbers(raw_input)
            canonical = spec.validate_ticket(numbers)
            evaluation = evaluate_tickets([canonical], frame, spec)
            row = evaluation.iloc[0]
            best_hits = int(row["best_hits"])
            best_contest = row["best_contest"]
            prize = bool(row["prize"])
            contest_txt = str(best_contest) if best_contest is not None else "—"
            prize_badge = (
                badge_html("Faixa premiada", "ok")
                if prize
                else badge_html("Sem premiação", "neutral")
            )
            st.markdown(
                f'<div class="li-surface" style="display:flex;align-items:center;'
                f'justify-content:space-between;flex-wrap:wrap;gap:0.75rem;">'
                f"{number_tiles_html(canonical, spec, accent=True)}"
                f'<div style="font-size:0.84rem;color:var(--li-text-secondary);">'
                f"Melhor acerto: <strong>{best_hits}</strong> "
                f"(concurso <strong>{contest_txt}</strong>) · {prize_badge}"
                f"</div></div>",
                unsafe_allow_html=True,
            )
        except (LotteryIntelligenceError, ValueError) as error:
            st.error(str(error))

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    if st.session_state.get("_public"):
        section_header("Jogos desta sessão", "O histórico é apagado ao recarregar a página")
        records = st.session_state.get(f"_tickets_{spec.slug}", [])
    else:
        section_header("Jogos salvos no banco", "Últimos 30 registros desta modalidade")
        records = load_tickets(get_settings().database_url, spec.slug, limit=30)
    if not records:
        empty_state(
            "Nenhum jogo salvo",
            "Gere jogos com a opção de salvamento ativada para vê-los listados e conferidos aqui.",
        )
        return

    evaluation = evaluate_tickets([record.numbers for record in records], frame, spec)
    rows = []
    for idx, record in enumerate(records):
        ev = evaluation.iloc[idx]
        rows.append(
            {
                "Jogo": spec.format_numbers(record.numbers),
                "Estratégia": STRATEGY_LABELS.get(record.strategy, record.strategy),
                "Semente": str(record.seed) if record.seed is not None else "—",
                "Melhor acerto": int(ev["best_hits"]),
                "Concurso": int(ev["best_contest"]) if pd.notna(ev["best_contest"]) else None,
                "Premiado": bool(ev["prize"]),
            }
        )
    saved_df = pd.DataFrame(rows)
    csv_download_button(
        saved_df,
        filename=f"{spec.slug}-jogos-salvos.csv",
        label="Exportar salvos (CSV)",
        key=f"li_saved_export_{spec.slug}",
    )
    show_table(saved_df, height=340)
    st.caption(
        "Conferência retroativa contra o histórico carregado: "
        "descreve o passado e não prevê sorteios futuros."
    )


def _render_strategy_comparison(*, spec: LotterySpec, report: LotteryReport) -> None:
    """Compare all 7 strategies side by side under the same seed."""
    section_header(
        "Comparação lado a lado", "Mesma semente para isolar o formato de cada estratégia"
    )
    c1, c2, c3 = st.columns([1.2, 1.2, 1.2], vertical_alignment="bottom")
    n_games = c1.number_input("Jogos por estratégia", min_value=5, max_value=100, value=30, step=5)
    seed = c2.number_input("Semente fixa", min_value=1, max_value=2**31 - 1, value=12345, step=1)
    run_cmp = c3.button("Executar comparação", type="primary", width="stretch")

    comparison_key = f"li_cmp_{spec.slug}_{report.first_contest}_{report.last_contest}"
    if run_cmp or comparison_key in st.session_state:
        if run_cmp:
            with st.spinner("Comparando estratégias..."):
                df = compare_strategies(
                    spec,
                    games=int(n_games),
                    seed=int(seed),
                    frequencies=_frequencies(report),
                )
            st.session_state[comparison_key] = df
        cmp_df: pd.DataFrame = st.session_state[comparison_key]
        display = cmp_df.copy()
        display["strategy"] = display["strategy"].map(lambda s: STRATEGY_LABELS.get(str(s), str(s)))
        display = display.rename(
            columns={
                "strategy": "Estratégia",
                "games": "Jogos",
                "unique": "Únicos",
                "mean_sum": "Soma média",
                "std_sum": "Desvio soma",
                "mean_evens": "Pares médios",
                "mean_pairs": "Pares consec.",
                "mean_bands": "Faixas médias",
                "mean_max_run": "Maior seq.",
                "note": "Obs.",
            }
        )
        show_table(display)
        st.caption(
            html.unescape(
                "As estratégias alteram apenas o formato das combinações "
                "(soma, paridade, dispersão). "
                "A probabilidade matemática de acerto permanece idêntica à referência aleatória."
            )
        )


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
        st.session_state[key] = (records + st.session_state.get(key, []))[:50]
        return len(records)
    return save_tickets(get_settings().database_url, records)


def _frequencies(report: LotteryReport) -> dict[int, int]:
    return {
        int(record["number"]): int(record["count"])
        for record in report.frequency.to_dict("records")
    }


def _parse_list_numbers(text: str) -> list[int]:
    cleaned = text.replace(";", ",").replace("-", ",").replace(" ", ",")
    parts = [p for p in cleaned.split(",") if p.strip()]
    if not parts:
        raise ValueError("Informe as dezenas desejadas antes de conferir.")
    return [int(p) for p in parts]


def _parse_numbers(text: str) -> frozenset[int]:
    if not text.strip():
        return frozenset()
    return frozenset(_parse_list_numbers(text))
