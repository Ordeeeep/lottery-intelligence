"""System database page: storage overview, gap checks, ingestion log and catalog."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.dashboard.components import (
    KpiItem,
    kpi_strip,
    section_header,
    show_table,
)
from app.dashboard.data import (
    database_engine_label,
    format_br_int,
    load_db_stats,
    load_ingestion_runs,
    load_missing_contests,
)
from lottery_intelligence.domain.registry import list_specs
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.settings import get_settings


def render(
    *,
    spec: LotterySpec | None,
    frame: pd.DataFrame | None,
    report: object = None,
    config_dir: str | None = None,
) -> None:
    """Render database status, integrity gaps, ingestion log and YAML catalog."""
    settings = get_settings()
    stats = load_db_stats(settings.database_url)
    specs = {s.slug: s for s in list_specs(config_dir=config_dir)}
    total_draws = sum(item.draws for item in stats)
    engine_label = database_engine_label(settings.database_url)

    kpi_strip(
        [
            KpiItem(label="Motor de banco", value=engine_label.split(" ")[0], sub=engine_label),
            KpiItem(
                label="Modalidades populadas",
                value=f"{len(stats)}/{len(specs)}",
                sub="No catálogo YAML",
            ),
            KpiItem(
                label="Total de sorteios",
                value=format_br_int(total_draws),
                sub="Armazenados localmente",
            ),
            KpiItem(
                label="Ambiente",
                value=settings.environment.upper(),
                sub="Configuração ativa",
            ),
        ]
    )

    section_header("Acervo armazenado", "Resumo por modalidade no banco de dados")
    if stats:
        rows = []
        for item in stats:
            missing = load_missing_contests(settings.database_url, item.lottery)
            rows.append(
                {
                    "Modalidade": specs[item.lottery].name
                    if item.lottery in specs
                    else item.lottery,
                    "Sorteios": item.draws,
                    "Concurso inicial": item.first_contest,
                    "Concurso final": item.last_contest,
                    "Data inicial": item.first_date.strftime("%d/%m/%Y")
                    if item.first_date
                    else "—",
                    "Data final": item.last_date.strftime("%d/%m/%Y") if item.last_date else "—",
                    "Lacunas": len(missing),
                }
            )
        show_table(pd.DataFrame(rows))
    else:
        st.warning("Nenhum sorteio armazenado no banco configurado.")

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    section_header("Histórico de atualizações", "Últimas execuções registradas em ingestion_runs")
    runs_df = load_ingestion_runs(settings.database_url, limit=20)
    if runs_df.empty:
        st.caption("Nenhuma execução de coleta registrada ainda na tabela de auditoria.")
    else:
        show_table(runs_df)

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    section_header("Catálogo declarativo de modalidades", "Regras carregadas de config/lotteries/")
    catalog_rows = [
        {
            "Modalidade": s.name,
            "Slug": s.slug,
            "Universo": f"{s.numbers.minimum}–{s.numbers.maximum}",
            "Sorteadas": s.draw_size,
            "Aposta": s.pick_size,
            "Sorteios/conc.": s.draws_per_contest,
            "Ordem": "Coluna" if s.numbers.order.value == "column" else "Crescente",
            "Espaço amostral": format_br_int(s.outcome_space)
            if s.outcome_space < 10**12
            else "> 10¹²",
        }
        for s in sorted(specs.values(), key=lambda x: x.name)
    ]
    show_table(pd.DataFrame(catalog_rows))

    with st.expander("Comandos de atualização e manutenção (CLI)"):
        st.code(
            "# Atualização incremental de todas as modalidades\n"
            "lottery-intel collect --all --sink database\n\n"
            "# Coleta específica de uma modalidade\n"
            "lottery-intel collect --lottery mega-sena --sink database\n\n"
            "# Estatísticas do banco\n"
            "lottery-intel db stats",
            language="bash",
        )
