"""Design system styles: tokens, palettes, SVG marks and CSS injection."""

from __future__ import annotations

from .theme import inject_theme
from .tokens import (
    DARK_PALETTE,
    FONT_MONO,
    FONT_SANS,
    LIGHT_PALETTE,
    ThemeMode,
    ThemePalette,
    get_palette,
    logo_svg,
    modality_accent,
)

__all__ = [
    "DARK_PALETTE",
    "FONT_MONO",
    "FONT_SANS",
    "LIGHT_PALETTE",
    "ThemeMode",
    "ThemePalette",
    "get_palette",
    "inject_theme",
    "logo_svg",
    "modality_accent",
]
