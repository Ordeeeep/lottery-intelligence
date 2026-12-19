"""Experimental ML laboratory: leakage-safe walk-forward backtesting."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.dashboard.components import (
    KpiItem,
    backtest_cumulative_figure,
    chart_config,
    empty_state,
    kpi_strip,
    section_header,
    show_table,
)
from app.dashboard.data import format_br_float
from app.dashboard.state import get_theme
from lottery_intelligence.analytics.reports import LotteryReport
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.exceptions import LotteryIntelligenceError
from lottery_intelligence.models.datasets import HistoryView
from lottery_intelligence.models.experiments import (
    ALPHA,
    MIN_TRAIN_DRAWS,
    baseline_moments,
    build_model,
    compare_models,
)

MODEL_LABELS: dict[str, str] = {
    "random": "Aleatório (baseline)",
    "frequency": "Frequência acumulada",
    "recent": "Frequência recente (50)",
    "cold": "Menos frequentes (controle)",
    "logistic": "Regressão logística",
}


def render(*, spec: LotterySpec, frame: pd.DataFrame, report: LotteryReport) -> None:
    """Render the real walk-forward backtesting lab."""
    theme = get_theme()
    view_size = report.draws

    expected_hits, variance = baseline_moments(spec)
    has_sklearn = _sklearn_available()
    available_models = ["random", "frequency", "recent", "cold"]
    if has_sklearn:
        available_models.append("logistic")

    kpi_strip(
        [
            KpiItem(
                label="Acertos esperados",
                value=format_br_float(expected_hits, 3),
                sub="Por jogo aleatório uniforme",
            ),
            KpiItem(
                label="Desvio teórico",
                value=format_br_float(variance**0.5, 3),
                sub="Hipergeométrica / Binomial",
            ),
            KpiItem(
                label="Nível de significância",
                value=f"α = {ALPHA:.2f}",
                sub="Teste bicaudal (z-score)",
            ),
            KpiItem(
                label="Scikit-learn",
                value="Disponível" if has_sklearn else "Ausente",
                sub="Regressão logística" if has_sklearn else "Extra [ml] opcional",
                tone="accent" if has_sklearn else "warn",
            ),
        ]
    )

    if view_size <= MIN_TRAIN_DRAWS:
        empty_state(
            f"Histórico insuficiente para backtesting ({view_size} sorteios)",
            f"A validação temporal exige mais de {MIN_TRAIN_DRAWS} sorteios no recorte selecionado "
            "para treinar exclusivamente no passado antes da primeira previsão. "
            "Amplie a janela de análise ou selecione outra modalidade.",
        )
        return

    section_header(
        "Configuração do backtesting walk-forward",
        "Cada previsão t usa apenas dados anteriores a t (sem vazamento temporal)",
    )

    max_test = max(10, view_size - MIN_TRAIN_DRAWS)
    with st.form("li_ml_backtest_form"):
        selected_models = st.multiselect(
            "Modelos para comparar",
            options=available_models,
            default=available_models,
            format_func=lambda m: MODEL_LABELS.get(m, m),
        )
        c1, c2, c3, c4 = st.columns(4)
        test_draws = c1.number_input(
            "Concursos testados",
            min_value=10,
            max_value=min(500, max_test),
            value=min(100, max_test),
            step=10,
        )
        train_window = c2.number_input(
            "Janela de treino",
            min_value=MIN_TRAIN_DRAWS,
            max_value=2000,
            value=min(500, view_size),
            step=50,
        )
        refit_every = c3.number_input(
            "Retreinar a cada",
            min_value=10,
            max_value=200,
            value=50,
            step=10,
        )
        seed = c4.number_input("Semente", min_value=1, max_value=2**31 - 1, value=42, step=1)
        run_btn = st.form_submit_button("Executar experimento", type="primary")

    state_key = f"li_ml_results_{spec.slug}_{report.first_contest}_{report.last_contest}"
    if run_btn:
        if not selected_models:
            st.warning("Selecione pelo menos um modelo.")
            return
        with st.spinner("Executando backtesting temporal sem vazamento..."):
            try:
                view = HistoryView.from_frame(frame, spec)
                models = [build_model(name) for name in selected_models]
                table, results = compare_models(
                    view,
                    models,
                    test_draws=int(test_draws),
                    train_window=int(train_window),
                    refit_every=int(refit_every),
                    seed=int(seed),
                )
            except LotteryIntelligenceError as error:
                st.error(str(error))
                return
        st.session_state[state_key] = {
            "table": table,
            "results": results,
            "expected": expected_hits,
        }

    saved = st.session_state.get(state_key)
    if saved is None:
        empty_state(
            "Pronto para executar o experimento",
            "Os modelos de baseline e regressão logística são sempre avaliados "
            "contra o valor teórico de um jogo aleatório uniforme.",
        )
        return

    table_df: pd.DataFrame = saved["table"]
    results = saved["results"]
    exp_hits: float = saved["expected"]

    st.plotly_chart(
        backtest_cumulative_figure(results, exp_hits, theme=theme, height=360),
        width="stretch",
        theme=None,
        config=chart_config(),
        key=f"ml_bt_{spec.slug}_{theme}",
    )

    section_header(
        "Comparação estatística dos modelos", "Baseline aleatório como régua obrigatória"
    )
    display = table_df.copy()
    display["model"] = display["model"].map(lambda m: MODEL_LABELS.get(str(m), str(m)))
    display["mean_hits"] = display["mean_hits"].round(4)
    display["expected_hits"] = display["expected_hits"].round(4)
    display["z_score"] = display["z_score"].round(3)
    display["p_value"] = display["p_value"].round(4)
    display = display.rename(
        columns={
            "model": "Modelo",
            "test_draws": "Testes",
            "mean_hits": "Acertos médios",
            "expected_hits": "Esperado",
            "z_score": "Z-score",
            "p_value": "p-valor",
            "prize_hits": "Premiados",
            "verdict": "Veredito",
        }
    )
    show_table(display)
    st.caption(
        "Em uma loteria justa, espera-se que todos os modelos apresentem resultado "
        "estatisticamente compatível com o acaso. Este módulo existe para demonstração "
        "científica, não para previsão."
    )


def _sklearn_available() -> bool:
    try:
        import sklearn  # noqa: F401
    except ImportError:
        return False
    return True
