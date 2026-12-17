"""Entrypoint for the public Streamlit Community Cloud app."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from app.dashboard.main import main  # noqa: E402

main(public=True)
