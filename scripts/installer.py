"""Prépare Tamis sur ce PC : uv run scripts/installer.py

Crée .env avec des secrets aléatoires, démarre PostgreSQL dans Docker et crée les tables.
Peut être relancé sans risque : les valeurs déjà remplies et les données sont gardées.
"""

import os
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

import psycopg
from psycopg import sql

ROOT = Path(__file__).parent.parent
HOST = "127.0.0.1:5433/tamis"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    env = ROOT / ".env"
    text = (env if env.exists() else ROOT / ".env.example").read_text(encoding="utf-8")

    def value(name: str) -> str:
        found = re.search(rf"^{name}=(.*)$", text, re.MULTILINE)
        return found[1].strip() if found else ""

    if value("DATABASE_URL_MIGRATION") and HOST not in value("DATABASE_URL_MIGRATION"):
        print("Votre .env vise une base en ligne. Déplacez ces adresses dans .env.production.")
        return 1
    password = {role: secrets.token_urlsafe(24) for role in ("migration", "api", "system")}
    if known := value("POSTGRES_PASSWORD"):
        password["migration"] = known
    relay = value("RELAY_SECRET") or secrets.token_urlsafe(32)
    new = {
        "POSTGRES_PASSWORD": password["migration"],
        "RELAY_SECRET": relay,
        "NUXT_RELAY_SECRET": relay,
        "NUXT_ANALYSE_SECRET": relay,
        "IP_HASH_SECRET": secrets.token_urlsafe(32),
        "NUXT_SESSION_PASSWORD": secrets.token_urlsafe(32),
    } | {
        f"DATABASE_URL_{role.upper()}": f"postgresql://tamis_{role}:{password[role]}@{HOST}"
        for role in password
    }
    for name, content in new.items():
        if not value(name):
            text, count = re.subn(rf"^{name}=.*$", f"{name}={content}", text, flags=re.MULTILINE)
            text += "" if count else f"{name}={content}\n"
    env.write_text(text, encoding="utf-8", newline="\n")
    print(".env est prêt.")

    docker = shutil.which("docker")
    if not docker:
        print("Installez puis démarrez Docker, et relancez cette commande.")
        return 1
    subprocess.run([docker, "compose", "up", "-d", "--wait"], cwd=ROOT, check=True)  # noqa: S603
    alembic = [sys.executable, "-m", "alembic", "-c", "api/alembic.ini", "upgrade", "head"]
    environment = {
        **os.environ,
        "DATABASE_URL_MIGRATION": value("DATABASE_URL_MIGRATION"),
    }
    subprocess.run(alembic, cwd=ROOT, check=True, env=environment)  # noqa: S603
    with psycopg.connect(value("DATABASE_URL_MIGRATION")) as db:
        for role in ("api", "system"):
            chosen = psycopg.conninfo.conninfo_to_dict(value(f"DATABASE_URL_{role.upper()}"))
            db.execute(
                sql.SQL("ALTER ROLE {} PASSWORD {}").format(
                    sql.Identifier(f"tamis_{role}"), sql.Literal(chosen["password"])
                )
            )
    print('Base prête. Suite : uv run --env-file .env tamis-admin cle "Moi"')
    return 0


if __name__ == "__main__":
    sys.exit(main())
