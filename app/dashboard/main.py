"""Lottery Intelligence dashboard (Streamlit entry point).

Run with::

    streamlit run app/dashboard/main.py

Data comes from the database configured by ``LI_DATABASE_URL``. Every page shows
the same statistical disclaimer: draws are random and nothing here predicts the
next result.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# ``streamlit run app/dashboard/main.py`` puts ``app/dashboard`` on sys.path, not
# the repository root, so ``import app.dashboard`` would fail. Make the root
# importable before anything else, keeping the app runnable from any directory.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from streamlit.errors import StreamlitSecretNotFoundError  # noqa: E402

from app.dashboard.components import (  # noqa: E402
    disclaimer_banner,
    empty_state,
    render_sidebar,
    render_topbar,
)
from app.dashboard.data import (  # noqa: E402
    database_engine_label,
    load_available,
    load_frame,
    load_last_collected_at,
)
from app.dashboard.refresh import render_refresh, shared  # noqa: E402
from app.dashboard.state import (  # noqa: E402
    NAV_BY_PAGE,
    WINDOWS,
    get_page,
    get_theme,
    get_window_label,
    init_preferences,
    query_param,
    sync_query_params,
)
from app.dashboard.styles import inject_theme, modality_accent  # noqa: E402
from app.dashboard.views import (  # noqa: E402
    delays,
    distributions,
    frequency,
    generator,
    ml_lab,
    overview,
    periods,
    system_db,
)
from app.dashboard.views import settings as settings_view  # noqa: E402
from lottery_intelligence.analytics.reports import LotteryReport, report_from_frame  # noqa: E402
from lottery_intelligence.domain.registry import list_specs  # noqa: E402
from lottery_intelligence.domain.spec import LotterySpec  # noqa: E402
from lottery_intelligence.settings import get_settings  # noqa: E402
from lottery_intelligence.statistics.frames import draw_count  # noqa: E402
from lottery_intelligence.statistics.periods import last_draws  # noqa: E402

ANALYTICAL_PAGES = {
    "Visão geral": overview.render,
    "Frequência": frequency.render,
    "Atrasos": delays.render,
    "Distribuições": distributions.render,
    "Períodos": periods.render,
    "Gerar jogos": generator.render,
    "Machine Learning": ml_lab.render,
}


def _load_streamlit_secrets() -> None:
    """Expose Streamlit Community Cloud secrets as ``LI_*`` environment vars."""
    for key in ("LI_DATABASE_URL", "LI_ENVIRONMENT", "LI_LOG_FORMAT", "LI_CONFIG_DIR"):
        if key in os.environ:
            continue
        try:
            if key in st.secrets:
                os.environ[key] = str(st.secrets[key])
        except (FileNotFoundError, StreamlitSecretNotFoundError):
            return


def _resolve_config_dir() -> str | None:
    """Return configured catalog path when it exists, else ``None`` (repo default)."""
    env_dir = os.getenv("LI_CONFIG_DIR")
    if env_dir and Path(env_dir).is_dir():
        return env_dir
    return None


@st.cache_data(max_entries=16, ttl=300, show_spinner=False)
def _report(frame: pd.DataFrame, spec: LotterySpec) -> LotteryReport:
    return report_from_frame(frame, spec)


def main(*, public: bool = False) -> None:
    """Render the complete Lottery Intelligence application shell."""
    st.set_page_config(
        page_title="Lottery Intelligence",
        page_icon=":material/analytics:",
        layout="wide",
        initial_sidebar_state="auto",
    )

    st.session_state["_public"] = public
    if not public:
        _load_streamlit_secrets()
    init_preferences()

    settings = get_settings()
    config_dir = _resolve_config_dir()
    specs = {spec.slug: spec for spec in list_specs(config_dir=config_dir)}
    service = shared(None if public else settings.database_url)
    db_label = "Público" if public else database_engine_label(settings.database_url)

    available = (
        list(service.history)
        if public
        else [
            slug for slug, draws in load_available(settings.database_url) if draws and slug in specs
        ]
    )

    if not available:
        inject_theme(get_theme())
        render_sidebar(
            specs=specs,
            available_slugs=[],
            selected_slug=None,
            window_draws=0,
        )
        page = get_page()
        nav = NAV_BY_PAGE[page]
        render_topbar(
            group=nav.group,
            title=nav.label,
            spec=None,
            window_label=get_window_label(),
            db_ok=False,
            db_label="Sem dados",
            theme=get_theme(),
        )
        disclaimer_banner()
        if page == "Configurações":
            settings_view.render()
            return
        if page == "Base de dados":
            system_db.render(spec=None, frame=None, config_dir=config_dir)
            return
        empty_state(
            "Nenhum dado no banco configurado",
            f"O banco ativo ({db_label}) não possui concursos carregados. "
            "Execute o comando abaixo para coletar resultados reais e recarregue a página.",
            code_hint="lottery-intel collect --all --sink database",
        )
        return

    render_refresh(service, [specs[s] for s in available])
    # Initial modality comes from URL query param or first sorted available.
    sorted_available = sorted(available)
    qp_lottery = query_param("lottery")
    initial_slug = (
        qp_lottery
        if qp_lottery in sorted_available
        else ("mega-sena" if "mega-sena" in sorted_available else sorted_available[0])
    )
    selected_slug = st.session_state.get("li_sidebar_lottery", initial_slug)
    if selected_slug not in sorted_available:
        selected_slug = initial_slug
    inject_theme(get_theme(), modality_color=modality_accent(selected_slug, get_theme()))

    # Load full frame first to display accurate window draw counts in sidebar.
    full_frame = (
        service.frame(selected_slug) if public else load_frame(settings.database_url, selected_slug)
    )
    window_label = get_window_label()
    window_size = WINDOWS.get(window_label)
    frame = last_draws(full_frame, window_size) if window_size is not None else full_frame
    window_draws = draw_count(frame)

    chosen_slug, window_label, page, theme = render_sidebar(
        specs=specs,
        available_slugs=sorted_available,
        selected_slug=selected_slug,
        window_draws=window_draws,
    )

    # Re-load if user switched modality during sidebar render.
    if chosen_slug is not None and chosen_slug != selected_slug:
        selected_slug = chosen_slug
        full_frame = (
            service.frame(selected_slug)
            if public
            else load_frame(settings.database_url, selected_slug)
        )
    window_size = WINDOWS.get(window_label)
    frame = last_draws(full_frame, window_size) if window_size is not None else full_frame
    spec = specs[selected_slug]

    sync_query_params(lottery=spec.slug, window=window_label, page=page, theme=theme)

    if frame.empty:
        nav = NAV_BY_PAGE[page]
        render_topbar(
            group=nav.group,
            title=nav.label,
            spec=spec,
            window_label=window_label,
            db_ok=False,
            db_label="Sem registros",
            theme=theme,
        )
        disclaimer_banner()
        empty_state(
            f"Sem dados de {spec.name} no banco configurado",
            "Execute a coleta desta modalidade e recarregue a página.",
            code_hint=f"lottery-intel collect --lottery {spec.slug} --sink database",
        )
        return

    nav = NAV_BY_PAGE[page]
    last_collected = None if public else load_last_collected_at(settings.database_url, spec.slug)
    render_topbar(
        group=nav.group,
        title=nav.label,
        spec=spec,
        window_label=window_label,
        last_collected_at=last_collected,
        db_ok=True,
        db_label=db_label.split(" ")[0],
        theme=theme,
    )
    disclaimer_banner()

    if page == "Base de dados":
        if public:
            st.subheader("Histórico público")
            rows = []
            for slug in available:
                snapshot = service.frame(slug)
                rows.append(
                    {
                        "Modalidade": specs[slug].name,
                        "Concursos": snapshot.contest.nunique(),
                        "Último concurso": int(snapshot.contest.max()),
                        "Data": snapshot.draw_date.max().strftime("%d/%m/%Y"),
                    }
                )
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
            st.caption("Resultados da Caixa e do espelho do Super Sete. Jogos privados por sessão.")
        else:
            system_db.render(spec=spec, frame=frame, config_dir=config_dir)
        return
    if page == "Configurações":
        settings_view.render(spec=spec, frame=frame)
        return

    report = _report(frame, spec)
    ANALYTICAL_PAGES[page](spec=spec, frame=frame, report=report)


if __name__ == "__main__":
    main()
