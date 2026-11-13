"""Tests for the operational scripts in ``scripts/``.

They run as subprocesses, exactly as the workflows do, so a broken CLI contract
(e.g. the Markdown table losing its line breaks) fails here.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from lottery_intelligence.database.engine import Database
from lottery_intelligence.domain.draw import Draw
from lottery_intelligence.domain.registry import project_root

SCRIPTS = project_root() / "scripts"


def run_script(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / args[0]), *args[1:]],
        cwd=project_root(),
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def test_render_status_writes_a_valid_table(tmp_path: Path) -> None:
    snapshots = tmp_path / "snapshots"
    snapshots.mkdir()
    (snapshots / "snapshot-mega-sena.json").write_text(
        json.dumps(
            [
                {
                    "lottery": "mega-sena",
                    "draws": 3084,
                    "first_contest": 1,
                    "last_contest": 3084,
                    "first_date": "1996-03-11",
                    "last_date": "2026-11-10",
                }
            ]
        ),
        encoding="utf-8",
    )
    (snapshots / "snapshot-quina.json").write_text(
        json.dumps([{"lottery": "quina", "draws": 7165, "first_contest": 1}]),
        encoding="utf-8",
    )
    output = tmp_path / "data-status.md"

    result = run_script("render_status.py", "--input", str(snapshots), "--output", str(output))

    assert result.returncode == 0, result.stderr
    text = output.read_text(encoding="utf-8")
    rows = [line for line in text.splitlines() if line.startswith("| mega-sena |")]
    assert len(rows) == 1, "each lottery must be its own table row"
    assert "| 3084 | 1 | 3084 | 1996-03-11 | 2026-11-10 |" in rows[0]
    # Every table row has the same number of cells.
    table = [line for line in text.splitlines() if line.startswith("|")]
    assert len({line.count("|") for line in table}) == 1
    assert "não prevê" not in text.lower() and "prever o próximo" in text


def test_render_status_handles_empty_input(tmp_path: Path) -> None:
    snapshots = tmp_path / "empty"
    snapshots.mkdir()
    output = tmp_path / "data-status.md"

    result = run_script("render_status.py", "--input", str(snapshots), "--output", str(output))

    assert result.returncode == 0
    assert "Nenhuma modalidade" in output.read_text(encoding="utf-8")


def test_export_draws_writes_ndjson(tmp_path: Path) -> None:
    import os

    url = f"sqlite+pysqlite:///{(tmp_path / 'export.db').as_posix()}"
    database = Database.from_url(url)
    database.create_schema()
    database.repository().upsert(
        [
            Draw(
                lottery="mega-sena",
                contest=index + 1,
                draw_date=__import__("datetime").date(2020, 1, 1),
                numbers=(1, 2, 3, 4, 5, 6),
                source="caixa",
            )
            for index in range(3)
        ]
    )
    database.dispose()

    env = {
        **os.environ,
        "LI_DATABASE_URL": url,
        "LI_DATA_DIR": str(tmp_path / "data"),
        "LI_LOG_LEVEL": "ERROR",
        "PYTHONIOENCODING": "utf-8",
    }
    result = run_script("export_draws.py", "--lottery", "mega-sena", env=env)

    assert result.returncode == 0, result.stderr
    exported = tmp_path / "data" / "processed" / "mega-sena.ndjson"
    assert exported.is_file()
    lines = [line for line in exported.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 3
