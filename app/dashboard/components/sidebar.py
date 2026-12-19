"""Collapsible, categorized sidebar navigation with theme switcher."""

from __future__ import annotations

import streamlit as st

from app.dashboard.state import (
    NAV_ITEMS,
    WINDOWS,
    get_page,
    get_theme,
    get_window_label,
    set_page,
    set_theme,
    set_window_label,
)
from app.dashboard.styles.tokens import ThemeMode, logo_svg, modality_accent
from lottery_intelligence import __version__
from lottery_intelligence.domain.spec import LotterySpec


def render_sidebar(
    *,
    specs: dict[str, LotterySpec],
    available_slugs: list[str],
    selected_slug: str | None,
    window_draws: int,
) -> tuple[str | None, str, str, ThemeMode]:
    """Render the full sidebar and return ``(lottery_slug, window_label, page, theme)``."""
    theme = get_theme()
    st.session_state["li_settings_theme"] = "Escuro" if theme == "dark" else "Claro"
    st.session_state["li_settings_window"] = get_window_label()

    with st.sidebar:
        st.markdown(
            f"""
            <div class="li-brand">
              {logo_svg(theme, size=26)}
              <div>
                <div class="li-brand-name">Lottery Intelligence</div>
                <div class="li-brand-sub">Análise estatística</div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Modality selector (real lotteries present in the database).
        chosen_slug: str | None = selected_slug
        if available_slugs:
            sorted_slugs = sorted(available_slugs)
            current_idx = sorted_slugs.index(selected_slug) if selected_slug in sorted_slugs else 0
            chosen_slug = st.selectbox(
                "Modalidade",
                sorted_slugs,
                index=current_idx,
                format_func=lambda value: specs[value].name,
                key="li_sidebar_lottery",
            )
            spec = specs[chosen_slug]
            dot_color = modality_accent(spec.slug, theme)
            st.markdown(
                f'<div style="display:flex;align-items:center;gap:6px;padding:0 2px 4px 2px;'
                f'font-size:0.71rem;color:var(--li-text-muted);font-variant-numeric:tabular-nums;">'
                f'<span class="li-dot" style="background:{dot_color};"></span>'
                f"{spec.pick_size} dezenas · universo "
                f"{spec.numbers.format(spec.numbers.minimum)}"
                f"–{spec.numbers.format(spec.numbers.maximum)}"
                f"</div>",
                unsafe_allow_html=True,
            )

            window_options = list(WINDOWS)
            w_current = get_window_label()
            w_idx = window_options.index(w_current) if w_current in window_options else 0
            chosen_window = st.selectbox(
                "Janela de análise",
                window_options,
                index=w_idx,
                key="li_sidebar_window",
            )
            if chosen_window != w_current:
                set_window_label(chosen_window)
                st.rerun()
        else:
            chosen_window = get_window_label()

        # Grouped navigation using real functional buttons (zero fake entries).
        active_page = get_page()
        current_group: str | None = None
        for item in NAV_ITEMS:
            if item.group != current_group and item != NAV_ITEMS[0]:
                current_group = item.group
                st.markdown(
                    f'<div class="li-nav-group">{current_group}</div>',
                    unsafe_allow_html=True,
                )
            is_active = item.page == active_page
            clicked = st.button(
                item.label,
                key=f"li_nav_{item.page}",
                icon=item.icon,
                type="secondary" if is_active else "tertiary",
                width="stretch",
            )
            if clicked and not is_active:
                set_page(item.page)
                st.rerun()

        # Theme switcher at footer.
        st.markdown('<div class="li-nav-group">APARÊNCIA</div>', unsafe_allow_html=True)
        is_dark = theme == "dark"
        toggled_light = st.toggle(
            "Modo claro",
            value=not is_dark,
            key="li_sidebar_theme_toggle",
        )
        new_theme: ThemeMode = "light" if toggled_light else "dark"
        if new_theme != theme:
            set_theme(new_theme)
            st.rerun()

        draws_text = f"{window_draws:,} sorteios".replace(",", ".") if window_draws else "Sem dados"
        st.markdown(
            f"""
            <div class="li-sidebar-meta">
              <span>{draws_text}</span>
              <span>v{__version__}</span>
            </div>
            <div class="li-sidebar-source">
              Dados: Caixa Econômica Federal<br/>Código aberto · Licença MIT
            </div>
            """,
            unsafe_allow_html=True,
        )

    return chosen_slug, get_window_label(), get_page(), get_theme()


__all__ = ["render_sidebar"]
