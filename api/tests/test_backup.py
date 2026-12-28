"""Sauvegarde chiffrée, puis restauration dans une base neuve."""

import os
from collections.abc import Callable, Iterator
from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from helpers import Tamis
from pyrage import x25519
from tamis_api import admin, backup
from tamis_api.backup import TABLES

TOKEN = "jeton-de-maintenance"  # noqa: S105
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
PATH = "/v1/maintenance/backup"


@pytest.fixture
def key(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> tuple[Path, str]:
    """Créée par la commande du propriétaire : le fichier privé, et la clé publique affichée."""
    path = tmp_path / "Tamis" / "cle.txt"
    assert admin._backup_key(path) == 0
    shown = capsys.readouterr().out
    assert "AGE-SECRET-KEY" not in shown
    return path, shown.split("BACKUP_PUBLIC_KEY=")[1].strip()


@pytest.fixture
def tamis(start: Callable[..., Tamis], key: tuple[Path, str]) -> Tamis:
    return start(maintenance_token=TOKEN, backup_public_key=key[1])


@pytest.fixture
def empty(database: str) -> Iterator[str]:
    """Une deuxième base, neuve et migrée."""
    url = database.rsplit("/", 1)[0] + "/tamis_restauree"
    with psycopg.connect(database, autocommit=True) as db:
        db.execute("DROP DATABASE IF EXISTS tamis_restauree")
        db.execute("CREATE DATABASE tamis_restauree")
    before, os.environ["DATABASE_URL_MIGRATION"] = os.environ["DATABASE_URL_MIGRATION"], url
    try:
        command.upgrade(Config(Path(__file__).parents[1] / "alembic.ini"), "head")
    finally:
        os.environ["DATABASE_URL_MIGRATION"] = before
    yield url
    with psycopg.connect(database, autocommit=True) as db:
        db.execute("DROP DATABASE tamis_restauree")


def test_only_with_the_token(tamis: Tamis) -> None:
    for headers in ({}, tamis.key(), {"Authorization": "Bearer "}):
        assert tamis.http.post(PATH, headers=headers).status_code == 401
        assert tamis.http.get(PATH, headers=headers).status_code == 401
    assert tamis.http.get(PATH, headers=HEADERS).status_code == 404  # aucune encore


def test_back_up_then_restore(
    tamis: Tamis, key: tuple[Path, str], empty: str, sales: bytes, tmp_path: Path
) -> None:
    tamis.owner()
    # Tout ce qui pourrait se perdre en route : accents, guillemets, sauts de ligne, texte vide.
    awa = tamis.key('Awa "Zoé", l\'été')
    job = tamis.send(awa, sales, objective="Où vend-on\nle plus, « \\N » ?").json()["id"]
    tamis.send(awa, sales, mode="auto")
    tamis.sql(
        "INSERT INTO job_reviews (job_id, kind, answer) VALUES (%s, 'types', %s)",
        job, '{"Téléphone": "text", "vide": "", "a,b": "\\"\\n"}',
    )  # fmt: skip
    tamis.sql("INSERT INTO llm_usage_daily (provider, calls, tokens) VALUES ('groq', 3, 900)")
    tamis.sql(
        "INSERT INTO recipes (client_id, file_name, columns, corrections)"
        " SELECT id, 'été.csv', '{montant,\"a,b\"}', '[{\"key\": 1}]' FROM clients"
    )
    tamis.sql(
        "INSERT INTO goals (client_id, measure, per, direction, target)"
        " SELECT id, 'Marge', 'month', 1, 0.1 FROM clients LIMIT 1"
    )
    tamis.sql(
        "INSERT INTO schedules (client_id, name, link, ai_enabled, weekday, next_run)"
        " SELECT id, 'Ventes', '\\x00ff', true, 1, '2027-01-04' FROM clients LIMIT 1"
    )
    tamis.sql("UPDATE jobs SET schedule_id = (SELECT id FROM schedules)")
    tamis.sql("INSERT INTO visits_daily (day, visits) VALUES ('2026-12-25', 7)")
    tamis.sql("INSERT INTO events_daily (kind) VALUES ('request')")
    tamis.sql("INSERT INTO visits_sources (day, source) VALUES ('2026-12-26', 'linkedin')")

    answer = tamis.http.post(PATH, headers=HEADERS)
    assert answer.status_code == 200, answer.text
    assert answer.json()["kept"] == 1
    closed = tamis.http.get(PATH, headers=HEADERS).content
    assert len(closed) == answer.json()["bytes"]
    assert closed.startswith(b"age-encryption.org/v1")
    file = tmp_path / "copie.zip.age"
    file.write_bytes(closed)

    def everything(url: str) -> list[object]:
        with psycopg.connect(url) as db:
            return [
                sorted(db.execute(f"SELECT t::text FROM {table} t").fetchall()) for table in TABLES
            ]

    before = everything(tamis.url)
    assert [len(rows) for rows in before] == [2, 1, 2, 1, 2, 1, 1, 1, 1, 1, 1]
    with psycopg.connect(empty) as db:
        assert admin._restore(db, key[0], file) == 0
    assert everything(empty) == before


def test_an_older_backup_still_opens(
    tamis: Tamis, key: tuple[Path, str], empty: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Faite avant l'ajout des compteurs par jour."""
    tamis.key()
    with monkeypatch.context() as before:
        before.setattr(backup, "TABLES", TABLES[:-1])
        tamis.http.post(PATH, headers=HEADERS)
    file = tmp_path / "copie.zip.age"
    file.write_bytes(tamis.http.get(PATH, headers=HEADERS).content)
    with psycopg.connect(empty) as db:
        assert admin._restore(db, key[0], file) == 0
        assert db.execute("SELECT count(*) FROM clients").fetchone() == (1,)


def test_never_over_existing_rows(
    tamis: Tamis, key: tuple[Path, str], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tamis.key()
    tamis.http.post(PATH, headers=HEADERS)
    file = tmp_path / "copie.zip.age"
    file.write_bytes(tamis.http.get(PATH, headers=HEADERS).content)
    with psycopg.connect(tamis.url) as db:
        assert admin._restore(db, key[0], file) == 1
    assert "n'est pas vide" in capsys.readouterr().err
    assert tamis.sql("SELECT count(*) FROM clients") == [(1,)]


def test_unreadable_without_the_right_key(
    tamis: Tamis, key: tuple[Path, str], empty: str, tmp_path: Path
) -> None:
    tamis.key()
    tamis.http.post(PATH, headers=HEADERS)
    closed = tamis.http.get(PATH, headers=HEADERS).content
    files = {"bonne": closed, "abimee": closed[:-1] + bytes([closed[-1] ^ 1])}
    for name, content in files.items():
        (tmp_path / name).write_bytes(content)
    other, invalid = tmp_path / "autre.txt", tmp_path / "invalide.txt"
    other.write_text(str(x25519.Identity.generate()))
    invalid.write_text("rien")
    with psycopg.connect(empty) as db:
        for chosen, name in (
            (other, "bonne"), (invalid, "bonne"), (tmp_path / "absente", "bonne"),
            (key[0], "abimee"),
        ):  # fmt: skip
            assert admin._restore(db, chosen, tmp_path / name) == 1
            assert db.execute("SELECT count(*) FROM clients").fetchone() == (0,)
        assert admin._restore(db, key[0], tmp_path / "bonne") == 0


def test_kept_for_fourteen_days(tamis: Tamis) -> None:
    folder = tamis.folder / "sauvegardes"
    folder.mkdir()
    old, recent = "2020-01-01T02-47-00.zip.age", "2999-01-01T02-47-00.zip.age"
    for name in (old, recent):
        (folder / name).write_bytes(b"x")
    # Base vide : l'échec est signalé et aucune sauvegarde ne disparaît.
    assert tamis.http.post(PATH, headers=HEADERS).status_code == 409
    assert (folder / old).exists()
    tamis.key()
    assert tamis.http.post(PATH, headers=HEADERS).json()["kept"] == 2
    assert not (folder / old).exists() and (folder / recent).exists()


def test_without_a_public_key(start: Callable[..., Tamis]) -> None:
    assert start(maintenance_token=TOKEN).http.post(PATH, headers=HEADERS).status_code == 503


def test_the_private_key_is_never_replaced(key: tuple[Path, str]) -> None:
    before = key[0].read_text(encoding="utf-8")
    assert admin._backup_key(key[0]) == 1
    assert key[0].read_text(encoding="utf-8") == before
