"""Centralized design tokens for Lottery Intelligence (Dark & Light themes).

Color values respect WCAG AA contrast against their paired surfaces. Modality
accents are intentionally muted so switching lotteries gives a subtle cue
without rewriting the whole product identity.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ThemeMode = Literal["dark", "light"]


@dataclass(frozen=True)
class ThemePalette:
    """Complete semantic color and surface tokens for a single theme mode."""

    mode: ThemeMode
    bg: str
    sidebar: str
    surface: str
    surface_elevated: str
    surface_hover: str
    border: str
    border_subtle: str
    text: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_soft: str
    accent_text: str
    info: str
    info_soft: str
    warning: str
    warning_soft: str
    danger: str
    danger_soft: str
    grid: str
    chart_neutral: str
    shadow_subtle: str
    heatmap_low: str
    heatmap_mid: str
    heatmap_high: str
    disclaimer_bg: str
    disclaimer_border: str
    disclaimer_text: str


DARK_PALETTE = ThemePalette(
    mode="dark",
    bg="#101214",
    sidebar="#141619",
    surface="#191C20",
    surface_elevated="#202429",
    surface_hover="#252A30",
    border="#2A2E34",
    border_subtle="#21252B",
    text="#F1F3F5",
    text_secondary="#A1A7B0",
    text_muted="#969FAA",
    accent="#34B889",
    accent_hover="#45CA9A",
    accent_soft="rgba(52, 184, 137, 0.14)",
    accent_text="#0C1713",
    info="#669DF6",
    info_soft="rgba(102, 157, 246, 0.14)",
    warning="#E6AD54",
    warning_soft="rgba(230, 173, 84, 0.12)",
    danger="#E16D75",
    danger_soft="rgba(225, 109, 117, 0.14)",
    grid="rgba(241, 243, 245, 0.065)",
    chart_neutral="#6E7784",
    shadow_subtle="0 1px 2px rgba(0, 0, 0, 0.32)",
    heatmap_low="#191C20",
    heatmap_mid="#225B47",
    heatmap_high="#34B889",
    disclaimer_bg="rgba(230, 173, 84, 0.07)",
    disclaimer_border="#E6AD54",
    disclaimer_text="#D9DFE6",
)

LIGHT_PALETTE = ThemePalette(
    mode="light",
    bg="#F6F7F9",
    sidebar="#FFFFFF",
    surface="#FFFFFF",
    surface_elevated="#F0F2F5",
    surface_hover="#E9ECEF",
    border="#E3E6EA",
    border_subtle="#ECEFF2",
    text="#181B20",
    text_secondary="#525B66",
    text_muted="#596474",
    accent="#087F5B",
    accent_hover="#066A4B",
    accent_soft="rgba(8, 127, 91, 0.10)",
    accent_text="#FFFFFF",
    info="#1D5FC4",
    info_soft="rgba(29, 95, 196, 0.10)",
    warning="#B4690E",
    warning_soft="rgba(180, 105, 14, 0.09)",
    danger="#C03943",
    danger_soft="rgba(192, 57, 67, 0.09)",
    grid="rgba(24, 27, 32, 0.07)",
    chart_neutral="#8792A2",
    shadow_subtle="0 1px 2px rgba(16, 24, 40, 0.05)",
    heatmap_low="#F0F2F5",
    heatmap_mid="#74C6A8",
    heatmap_high="#087F5B",
    disclaimer_bg="rgba(180, 105, 14, 0.07)",
    disclaimer_border="#B4690E",
    disclaimer_text="#3A3124",
)

PALETTES: dict[ThemeMode, ThemePalette] = {
    "dark": DARK_PALETTE,
    "light": LIGHT_PALETTE,
}

FONT_SANS = (
    '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, '
    '"Helvetica Neue", Arial, sans-serif'
)
FONT_MONO = '"IBM Plex Mono", ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace'

#: Subtle, desaturated brand hints for each lottery modality.
#: Used strictly for small indicator dots, chips and thin accents.
MODALITY_ACCENTS: dict[str, tuple[str, str]] = {
    "mega-sena": ("#34B889", "#087F5B"),
    "lotofacil": ("#9E7AD6", "#6D41B3"),
    "quina": ("#669DF6", "#1D5FC4"),
    "lotomania": ("#E08A4E", "#B85C1B"),
    "dupla-sena": ("#E16D75", "#B53842"),
    "timemania": ("#D9BE4C", "#8C7500"),
    "dia-de-sorte": ("#D9A557", "#996A1E"),
    "super-sete": ("#59B8C2", "#1B7A85"),
}


def get_palette(mode: ThemeMode = "dark") -> ThemePalette:
    """Return the palette for ``mode``, falling back to dark."""
    return PALETTES.get(mode, DARK_PALETTE)


def modality_accent(slug: str, mode: ThemeMode = "dark") -> str:
    """Subtle identification color for a lottery modality."""
    dark_color, light_color = MODALITY_ACCENTS.get(slug, ("#34B889", "#087F5B"))
    return dark_color if mode == "dark" else light_color


def logo_svg(mode: ThemeMode = "dark", size: int = 24) -> str:
    """Inline minimalist SVG brand mark adapted to the active theme."""
    p = get_palette(mode)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" '
        f'width="{size}" height="{size}" fill="none" role="img" aria-label="LI">'
        f'<rect x="1" y="1" width="30" height="30" rx="7" fill="{p.surface_elevated}" '
        f'stroke="{p.border}" stroke-width="1.5"/>'
        f'<rect x="7" y="18" width="4" height="7" rx="1" fill="{p.accent}" fill-opacity="0.45"/>'
        f'<rect x="14" y="12" width="4" height="13" rx="1" fill="{p.accent}" fill-opacity="0.72"/>'
        f'<rect x="21" y="7" width="4" height="18" rx="1" fill="{p.accent}"/>'
        f'<circle cx="9" cy="14" r="1.5" fill="{p.text}"/>'
        f'<circle cx="16" cy="8.5" r="1.5" fill="{p.text}"/>'
        f"</svg>"
    )


__all__ = [
    "DARK_PALETTE",
    "FONT_MONO",
    "FONT_SANS",
    "LIGHT_PALETTE",
    "MODALITY_ACCENTS",
    "PALETTES",
    "ThemeMode",
    "ThemePalette",
    "get_palette",
    "logo_svg",
    "modality_accent",
]
