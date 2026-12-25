"""Vérifie que la dernière sauvegarde en ligne s'ouvre et se restaure. À lancer chaque trimestre.

docker compose up -d --wait
uv run --env-file .env.production scripts/essai_restauration.py

Une base jetable est créée sur ce PC, remplie, puis supprimée. La base en ligne n'est pas touchée.
"""

import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

import psycopg

ROOT = Path(__file__).parent.parent
NAME = "tamis_essai_restauration"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    local = os.environ.get("TEST_DATABASE_URL") or _local_address()
    if urlsplit(local).hostname not in ("127.0.0.1", "localhost"):
        print("Cet essai se fait seulement sur ce PC.")
        return 1
    environment = os.environ | {
        "DATABASE_URL_MIGRATION": local.rsplit("/", 1)[0] + f"/{NAME}",
        "PYTHONUTF8": "1",
    }
    with psycopg.connect(local, autocommit=True) as db:
        db.execute(f"DROP DATABASE IF EXISTS {NAME}")
        db.execute(f"CREATE DATABASE {NAME}")
        try:
            for command in (
                ["alembic", "-c", "api/alembic.ini", "upgrade", "head"],
                ["tamis_api.admin", "restaurer", *sys.argv[1:]],
            ):
                step = [sys.executable, "-m", *command]
                if code := subprocess.run(step, cwd=ROOT, env=environment).returncode:  # noqa: S603
                    print("ESSAI RATÉ : la sauvegarde n'a pas pu être restaurée.")
                    return code
        finally:
            db.execute(f"DROP DATABASE {NAME}")
    print("ESSAI RÉUSSI. La base jetable est supprimée.")
    return 0


def _local_address() -> str:
    text = (ROOT / ".env").read_text(encoding="utf-8")
    found = re.search(r"^DATABASE_URL_MIGRATION=(.+)$", text, re.MULTILINE)
    return found[1].strip() if found else ""


if __name__ == "__main__":
    sys.exit(main())
