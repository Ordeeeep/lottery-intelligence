"""Table helpers: consistent dataframes, pagination, search and CSV export."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st


def show_table(
    frame: pd.DataFrame,
    *,
    height: int | None = None,
    column_config: dict[str, Any] | None = None,
) -> None:
    """Consistent dataframe rendering across the application."""
    kwargs: dict[str, Any] = {"hide_index": True, "width": "stretch"}
    if height is not None:
        kwargs["height"] = height
    if column_config is not None:
        kwargs["column_config"] = column_config
    st.dataframe(frame, **kwargs)


def csv_download_button(
    frame: pd.DataFrame,
    *,
    filename: str,
    label: str = "Exportar CSV",
    key: str | None = None,
) -> None:
    """Render a clean CSV export button (UTF-8 with BOM for Excel PT-BR)."""
    payload = frame.to_csv(index=False, sep=";").encode("utf-8-sig")
    st.download_button(
        label=label,
        data=payload,
        file_name=filename,
        mime="text/csv",
        icon=":material/download:",
        key=key,
    )


def paginate_frame(
    frame: pd.DataFrame,
    *,
    page_size: int,
    key_prefix: str,
) -> pd.DataFrame:
    """Simple, deterministic pagination bar for tabular views."""
    total_rows = len(frame)
    if total_rows <= page_size:
        return frame

    total_pages = (total_rows + page_size - 1) // page_size
    page_key = f"{key_prefix}_page"
    current = int(st.session_state.get(page_key, 1))
    current = max(1, min(current, total_pages))

    start = (current - 1) * page_size
    end = min(start + page_size, total_rows)
    sliced = frame.iloc[start:end]

    info_col, nav_col = st.columns([2.2, 2.8], vertical_alignment="center")
    info_col.caption(f"Mostrando {start + 1}–{end} de {total_rows} registros")
    with nav_col:
        prev_c, num_c, next_c = st.columns([1.35, 1.0, 1.35], vertical_alignment="center")
        if prev_c.button(
            "Anterior",
            key=f"{key_prefix}_prev",
            disabled=current <= 1,
            width="stretch",
        ):
            st.session_state[page_key] = current - 1
            st.rerun()
        num_c.markdown(
            f'<div style="text-align:center;font-size:0.75rem;'
            f'color:var(--li-text-muted);font-variant-numeric:tabular-nums;">'
            f"Pág. {current}/{total_pages}</div>",
            unsafe_allow_html=True,
        )
        if next_c.button(
            "Próxima",
            key=f"{key_prefix}_next",
            disabled=current >= total_pages,
            width="stretch",
        ):
            st.session_state[page_key] = current + 1
            st.rerun()
    return sliced


__all__ = ["csv_download_button", "paginate_frame", "show_table"]
