"""Tests for the command line interface."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lottery_intelligence import __version__
from lottery_intelligence.cli import build_parser, main


def test_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["--version"])
    assert excinfo.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_parser_requires_a_command() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args([])


def test_list_lotteries_table(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["lotteries"]) == 0
    out = capsys.readouterr().out
    assert "mega-sena" in out
    assert "50,063,860" in out
    assert "super-sete" in out
    assert "time_coracao" in out


def test_list_lotteries_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["lotteries", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert len(payload) == 8
    slugs = {item["slug"] for item in payload}
    assert "dia-de-sorte" in slugs
    assert payload[0]["numbers"]["draw_size"] >= 1


def test_unknown_config_dir_fails_gracefully(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    exit_code = main(["--config-dir", str(tmp_path / "nope"), "lotteries"])
    assert exit_code == 1
    assert "catalog directory not found" in capsys.readouterr().err


def test_json_log_format_option(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    config_dir = tmp_path / "catalog"
    config_dir.mkdir()
    (config_dir / "demo.yaml").write_text(
        "slug: demo\nname: Demo\nprovider_slug: demo\n"
        "numbers:\n  minimum: 1\n  maximum: 10\n  draw_size: 5\n  pick_size: 5\n"
        "prize_tiers: [5]\n",
        encoding="utf-8",
    )
    assert main(["--config-dir", str(config_dir), "--log-format", "json", "lotteries"]) == 0


def test_collect_requires_a_target(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["collect"]) == 2
    assert "--lottery" in capsys.readouterr().err


def test_collect_rejects_unknown_lottery(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["collect", "--lottery", "loteria-inexistente"]) == 1
    assert "Unknown lottery" in capsys.readouterr().err


def test_collect_parser_accepts_options() -> None:
    args = build_parser().parse_args(
        [
            "collect",
            "--lottery",
            "mega-sena",
            "--lottery",
            "quina",
            "--full",
            "--limit",
            "5",
            "--force",
            "--dry-run",
            "--json",
        ]
    )
    assert args.lotteries == ["mega-sena", "quina"]
    assert args.full is True
    assert args.limit == 5
    assert args.force is True
    assert args.dry_run is True
    assert args.json is True


def test_collect_parser_all_flag() -> None:
    args = build_parser().parse_args(["collect", "--all"])
    assert args.all is True
    assert args.lotteries is None
    assert args.full is False


def test_cli_uses_configured_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from lottery_intelligence.domain.registry import default_config_dir

    monkeypatch.setenv("LI_CONFIG_DIR", str(tmp_path))
    assert main(["lotteries"]) == 1
    assert main(["--config-dir", str(default_config_dir()), "lotteries"]) == 0
