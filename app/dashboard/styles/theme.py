"""Theme injection engine: compiles design tokens + global.css for Streamlit."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import streamlit as st

from .tokens import ThemeMode, ThemePalette, get_palette

_CSS_PATH = Path(__file__).with_name("global.css")


@lru_cache(maxsize=1)
def _load_base_css() -> str:
    return _CSS_PATH.read_text(encoding="utf-8")


def _palette_variables(palette: ThemePalette, modality_color: str | None = None) -> str:
    df_filter = "invert(0.92) hue-rotate(180deg)" if palette.mode == "light" else "none"
    accent_mod = modality_color or palette.accent
    return "\n".join(
        [
            ":root {",
            f"  --li-bg: {palette.bg};",
            f"  --li-sidebar: {palette.sidebar};",
            f"  --li-surface: {palette.surface};",
            f"  --li-surface-elevated: {palette.surface_elevated};",
            f"  --li-surface-hover: {palette.surface_hover};",
            f"  --li-border: {palette.border};",
            f"  --li-border-subtle: {palette.border_subtle};",
            f"  --li-text: {palette.text};",
            f"  --li-text-secondary: {palette.text_secondary};",
            f"  --li-text-muted: {palette.text_muted};",
            f"  --li-accent: {palette.accent};",
            f"  --li-modality-accent: {accent_mod};",
            f"  --li-accent-hover: {palette.accent_hover};",
            f"  --li-accent-soft: {palette.accent_soft};",
            f"  --li-accent-text: {palette.accent_text};",
            f"  --li-info: {palette.info};",
            f"  --li-info-soft: {palette.info_soft};",
            f"  --li-warning: {palette.warning};",
            f"  --li-warning-soft: {palette.warning_soft};",
            f"  --li-danger: {palette.danger};",
            f"  --li-danger-soft: {palette.danger_soft};",
            f"  --li-disclaimer-bg: {palette.disclaimer_bg};",
            f"  --li-disclaimer-border: {palette.disclaimer_border};",
            f"  --li-disclaimer-text: {palette.disclaimer_text};",
            f"  --li-shadow-subtle: {palette.shadow_subtle};",
            f"  --li-dataframe-filter: {df_filter};",
            "}",
        ]
    )


def inject_theme(mode: ThemeMode = "dark", *, modality_color: str | None = None) -> ThemePalette:
    """Inject the compiled CSS variables and global stylesheet once per run."""
    palette = get_palette(mode)
    css = f"<style>\n{_palette_variables(palette, modality_color)}\n\n{_load_base_css()}\n</style>"
    st.markdown(css, unsafe_allow_html=True)
    return palette


__all__ = ["inject_theme"]
