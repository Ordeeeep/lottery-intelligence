"""Start a self-contained SQLite dashboard from a checkout."""

import os
import subprocess
import sys
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parent
    os.chdir(root)
    (root / "data").mkdir(exist_ok=True)
    os.environ["LI_DATABASE_URL"] = "sqlite+pysqlite:///./data/lottery.db"
    os.environ["LI_CONFIG_DIR"] = str(root / "config" / "lotteries")
    os.environ["PYTHONPATH"] = os.pathsep.join([str(root / "src"), str(root)])
    for args in (
        ["-m", "alembic", "upgrade", "head"],
        ["scripts/seed.py"],
        [
            "-m",
            "streamlit",
            "run",
            "app/dashboard/main.py",
            "--server.address=127.0.0.1",
            "--server.port=8502",
            "--browser.serverAddress=localhost",
            "--browser.gatherUsageStats=false",
        ],
    ):
        subprocess.run([sys.executable, *args], check=True)


if __name__ == "__main__":
    main()
