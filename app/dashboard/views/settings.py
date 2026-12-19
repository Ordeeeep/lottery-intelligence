"""Settings page: appearance, table density, cache management and system info."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.dashboard.components import section_header
from app.dashboard.data import clear_all_caches, database_engine_label
from app.dashboard.state import (
    WINDOWS,
    get_rows_per_page,
    get_theme,
    get_window_label,
    set_rows_per_page,
    set_theme,
    set_window_label,
)
from lottery_intelligence import __version__
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.settings import get_settings


def _apply_theme() -> None:
    light = st.session_state["li_settings_theme"] == "Claro"
    set_theme("light" if light else "dark")
    st.session_state["li_sidebar_theme_toggle"] = light


def _apply_window() -> None:
    label = st.session_state["li_settings_window"]
    set_window_label(label)
    st.session_state["li_sidebar_window"] = label


def render(
    *,
    spec: LotterySpec | None = None,
    frame: pd.DataFrame | None = None,
    report: object = None,
) -> None:
    """Render user preferences and system metadata."""
    settings = get_settings()
    current_theme = get_theme()

    left, right = st.columns([1.2, 1], gap="large")
    with left:
        section_header("Aparência e exibição", "Preferências aplicadas imediatamente")
        st.caption("O tema e o período são compartilhados com o menu lateral.")
        st.radio(
            "Tema da interface",
            ["Escuro", "Claro"],
            index=0 if current_theme == "dark" else 1,
            horizontal=True,
            key="li_settings_theme",
            on_change=_apply_theme,
        )
        st.selectbox(
            "Período de análise",
            list(WINDOWS),
            index=list(WINDOWS).index(get_window_label()),
            key="li_settings_window",
            on_change=_apply_window,
        )
        rows = st.select_slider(
            "Registros por página nas tabelas paginadas",
            options=[10, 15, 25, 50, 100],
            value=get_rows_per_page() if get_rows_per_page() in (10, 15, 25, 50, 100) else 15,
            key="li_settings_rows",
        )
        set_rows_per_page(int(rows))

        st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)
        section_header("Cache de dados", "Recarrega leituras do banco configurado")
        if st.button(
            "Limpar cache e recarregar dados", icon=":material/refresh:", type="secondary"
        ):
            clear_all_caches()
            st.success("Cache invalidado com sucesso.")
            st.rerun()

    with right:
        section_header("Sobre a plataforma", f"v{__version__}")
        engine_lbl = (
            "Histórico público"
            if st.session_state.get("_public")
            else database_engine_label(settings.database_url)
        )
        st.markdown(
            f"""
            <div class="li-surface">
              <ul class="li-note-list">
                <li class="li-note-item">Versão: <strong>{__version__}</strong></li>
                <li class="li-note-item">Banco ativo: <strong>{engine_lbl}</strong></li>
                <li class="li-note-item">Ambiente: <strong>{settings.environment}</strong></li>
                <li class="li-note-item">Fuso de exibição: <strong>America/Sao_Paulo</strong></li>
                <li class="li-note-item">Licença: <strong>MIT (open source)</strong></li>
              </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.caption(
            "Dados públicos provenientes da API oficial da Caixa Econômica Federal "
            "(com espelho documentado para Super Sete). "
            "Este projeto não possui afiliação com a Caixa Econômica Federal."
        )
        st.markdown(
            "[Repositório no GitHub](https://github.com/Ordeeeep/lottery-intelligence) · "
            "[Documentação](https://github.com/Ordeeeep/lottery-intelligence/tree/main/docs)"
        )
