"""Une vraie base PostgreSQL : celle de TEST_DATABASE_URL, sinon un conteneur jetable."""

import os
import shutil
import subprocess
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from helpers import RELAY, Tamis
from tamis_api.config import Settings
from tamis_api.main import create_app

ROOT = Path(__file__).parents[2]


@pytest.fixture(scope="session")
def server() -> Iterator[str]:
    if url := os.environ.get("TEST_DATABASE_URL"):
        yield url
        return
    docker = shutil.which("docker")
    if not docker or subprocess.run([docker, "info"], capture_output=True).returncode:  # noqa: S603
        pytest.skip("Docker est nécessaire pour les tests de l'API")
    started = subprocess.run(  # noqa: S603
        [docker, "run", "-d", "--rm", "-e", "POSTGRES_PASSWORD=test", "-p", "127.0.0.1::5432",
         "--tmpfs", "/var/lib/postgresql", "postgres:18-alpine", "-c", "fsync=off"],
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    container = started.stdout.strip()
    try:
        port = subprocess.run(  # noqa: S603
            [docker, "port", container, "5432"], capture_output=True, text=True, check=True
        ).stdout.strip().rsplit(":", 1)[1]  # fmt: skip
        yield f"postgresql://postgres:test@127.0.0.1:{port}/postgres"
    finally:
        subprocess.run([docker, "stop", "-t", "1", container], capture_output=True)  # noqa: S603


@pytest.fixture(scope="session")
def database(server: str) -> str:
    for attempt in range(60):
        try:
            with psycopg.connect(server, connect_timeout=2):
                break
        except psycopg.OperationalError:
            if attempt == 59:
                raise
            time.sleep(0.5)
    os.environ["DATABASE_URL_MIGRATION"] = server
    command.upgrade(Config(ROOT / "api" / "alembic.ini"), "head")
    with psycopg.connect(server) as db:
        for role in ("tamis_api", "tamis_system"):
            db.execute(f"ALTER ROLE {role} PASSWORD 'test'")  # noqa: S608
    return server


@pytest.fixture
def start(database: str, tmp_path: Path) -> Iterator[Callable[..., Tamis]]:
    """Le répartiteur ne tourne pas seul : chaque test décide quand il travaille."""
    with psycopg.connect(database) as db:
        db.execute(
            "TRUNCATE clients, login_failures, llm_usage_daily, key_requests, messages,"
            " subscribers, visitors, visits_daily, login_codes, accounts_daily,"
            " browser_errors, events_daily, announcements, visits_sources,"
            " answers_daily, answer_votes, open_questions, mailings, status_checks CASCADE"
        )
    opened = []

    def launch(**changes: Any) -> Tamis:
        def url(role: str) -> str:
            return database.replace(database.split("//")[1].split("@")[0], f"{role}:test", 1)

        settings = Settings(
            **{
                "database_api": url("tamis_api"),
                "database_system": url("tamis_system"),
                "relay_secret": RELAY["X-Relay-Secret"],
                "ip_hash_secret": "adresses-de-test",
                "web_origin": "https://site.exemple",
                "storage_path": tmp_path,
                "retention_days": 7,
            }
            | changes
        )
        http = TestClient(create_app(settings, background=False), raise_server_exceptions=False)
        http.__enter__()
        opened.append(http)
        return Tamis(database, tmp_path, http)

    yield launch
    for http in opened:
        http.__exit__(None, None, None)


@pytest.fixture
def tamis(start: Callable[..., Tamis]) -> Tamis:
    return start()


@pytest.fixture(scope="session")
def sales() -> bytes:
    """Petit fichier avec un doublon, une case vide, une variante et une date mal lue."""
    lines = ["Date;Ville;Montant;Téléphone"]
    for i in range(240):
        city = ("Abidjan", "Bouaké", "Korhogo")[i % 3]
        amount = 1000 + (i * 7919) % 997 + (500 if city == "Korhogo" else 0)
        lines.append(f"{i % 28 + 1:02}/{i % 12 + 1:02}/2025;{city};{amount};07 01 02 {i % 90 + 10}")
    lines[5] = lines[5].replace("Bouaké", "bouake")
    lines[9] = "09/09/2025;Korhogo;;07 01 02 99"
    lines.append(lines[1])
    return ("\n".join(lines) + "\n").encode()
