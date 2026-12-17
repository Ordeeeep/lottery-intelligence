"""Lottery Intelligence dashboard (Streamlit entry point).

Run with::

    streamlit run app/dashboard/main.py

Data comes from the database configured by ``LI_DATABASE_URL``. Every page shows
the same disclaimer: draws are random and nothing here predicts the next one.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# ``streamlit run app/dashboard/main.py`` puts ``app/dashboard`` on sys.path, not
# the repository root, so ``import app.components`` would fail. Make the root
# importable before anything else, and keep the app runnable from any directory.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st  # noqa: E402

from app.components import disclaimer_banner  # noqa: E402
from app.dashboard.data import load_available, load_frame  # noqa: E402
from app.dashboard.views import (  # noqa: E402
    delays,
    distributions,
    frequency,
    generator,
    overview,
    periods,
)
from lottery_intelligence.analytics.reports import report_from_frame  # noqa: E402
from lottery_intelligence.domain.registry import list_specs  # noqa: E402
from lottery_intelligence.settings import get_settings  # noqa: E402
from lottery_intelligence.statistics.frames import draw_count  # noqa: E402
from lottery_intelligence.statistics.periods import last_draws  # noqa: E402

WINDOWS: dict[str, int | None] = {
    "100 últimos": 100,
    "500 últimos": 500,
    "1.000 últimos": 1000,
    "Tudo": None,
}

PAGES = {
    "Visão geral": overview.render,
    "Frequência": frequency.render,
    "Atrasos": delays.render,
    "Distribuições": distributions.render,
    "Períodos": periods.render,
    "Gerar jogos": generator.render,
}


def _load_streamlit_secrets() -> None:
    """Expose dashboard secrets as the environment variables used by settings."""
    try:
        secrets = st.secrets.to_dict()
    except FileNotFoundError:
        return

    for key in ("LI_DATABASE_URL", "LI_ENVIRONMENT", "LI_LOG_FORMAT", "LI_CONFIG_DIR"):
        if key not in os.environ and key in secrets:
            os.environ[key] = str(secrets[key])


def _query(key: str) -> str | None:
    """Read a string query parameter, or ``None`` when absent/empty."""
    value = st.query_params.get(key)
    return value if isinstance(value, str) and value else None


def _index_of(options: list[str], value: str | None) -> int:
    """Index of ``value`` in ``options``, defaulting to 0 when unknown."""
    if value is not None and value in options:
        return options.index(value)
    return 0


def main(*, public: bool = False) -> None:
    """Render the whole dashboard for the current sidebar selection."""
    st.set_page_config(
        page_title="Lottery Intelligence",
        page_icon="🍀",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.session_state["_public"] = public
    if not public:
        _load_streamlit_secrets()
    settings = get_settings()

    # Load lottery definitions from the configured catalog directory.
    config_dir = settings.config_dir
    specs = {spec.slug: spec for spec in list_specs(config_dir=config_dir)}

    st.sidebar.title("Lottery Intelligence")
    st.sidebar.caption("Análise estatística das loterias brasileiras")

    if public:
        from scripts.seed import TOTALS

        available = list(TOTALS)
    else:
        available = [slug for slug, draws in load_available(settings.database_url) if draws]
    available = [slug for slug in available if slug in specs]

    if not available:
        st.title("Lottery Intelligence")
        st.warning(
            "Nenhum dado no banco configurado.\n\n"
            "Rode `lottery-intel collect --all --sink database` e recarregue a página.",
            icon="⚠️",
        )
        st.stop()

    slug = st.sidebar.selectbox(
        "Modalidade",
        sorted(available),
        index=_index_of(sorted(available), _query("lottery")),
        format_func=lambda value: specs[value].name,
    )
    spec = specs[slug]

    if public:
        from app.dashboard.data import public_frame

        frame = public_frame(slug)
        st.sidebar.caption(
            f"Último concurso: {int(frame.contest.max())} · {frame.draw_date.max():%d/%m/%Y}"
        )
    else:
        frame = load_frame(settings.database_url, spec.slug)
    if frame.empty:
        st.title("Lottery Intelligence")
        st.warning(
            f"Sem dados de {spec.name} no banco configurado.\n\n"
            f"Rode `lottery-intel collect --lottery {spec.slug} --sink database` "
            "e recarregue a página.",
            icon="⚠️",
        )
        st.stop()

    window_label = st.sidebar.selectbox(
        "Janela de análise",
        list(WINDOWS),
        index=_index_of(list(WINDOWS), _query("window")),
    )
    window = WINDOWS[window_label]

    if window is not None:
        frame = last_draws(frame, window)

    page = st.sidebar.radio(
        "Página",
        list(PAGES),
        index=_index_of(list(PAGES), _query("page")),
    )

    # Keep the URL in sync so a view can be shared as a link.
    wanted = {
        "lottery": spec.slug,
        "window": window_label,
        "page": page,
    }

    for key, value in wanted.items():
        if st.query_params.get(key) != value:
            st.query_params[key] = value

    st.sidebar.caption(f"{draw_count(frame):,} sorteios na janela".replace(",", "."))
    st.sidebar.divider()
    st.sidebar.caption("Dados: Caixa Econômica Federal · projeto open source MIT")

    disclaimer_banner()
    report = report_from_frame(frame, spec)
    PAGES[page](spec=spec, frame=frame, report=report)


if __name__ == "__main__":
    main()
