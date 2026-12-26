"""Purge quotidienne : ce qui a expiré disparaît, le reste ne bouge pas."""

import os
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from helpers import Tamis
from tamis_api import storage

TOKEN = "jeton-de-maintenance"  # noqa: S105
HEADERS = {"Authorization": f"Bearer {TOKEN}"}


NOTHING = {
    "orphans": 0, "failures": 0,
    "requests": 0, "new_requests": 0, "messages": 0, "new_messages": 0,
    "errors": 0, "new_errors": 0,
}  # fmt: skip


@pytest.fixture
def tamis(start: Callable[..., Tamis]) -> Tamis:
    return start(maintenance_token=TOKEN)


def purge(tamis: Tamis) -> dict[str, int]:
    answer = tamis.http.post("/v1/maintenance/purge", headers=HEADERS)
    assert answer.status_code == 200, answer.text
    found: dict[str, int] = answer.json()
    return found


def _folder(tamis: Tamis, name: str, days: int) -> Any:
    folder = tamis.folder / "jobs" / name
    folder.mkdir(parents=True)
    (folder / "source").write_text("reste")
    then = time.time() - days * 86400
    os.utime(folder / "source", (then, then))
    return folder


def test_only_with_the_token(tamis: Tamis, start: Callable[..., Tamis]) -> None:
    path = "/v1/maintenance/purge"
    assert tamis.http.post(path).status_code == 401
    for wrong in (tamis.key(), {"Authorization": "Bearer é".encode()}):
        assert tamis.http.post(path, headers=wrong).status_code == 401
    # Sans jeton réglé sur le serveur, rien ne passe, pas même un jeton vide.
    closed = start()
    for headers in (HEADERS, {"Authorization": "Bearer "}):
        assert closed.http.post(path, headers=headers).status_code == 401


def test_expired_files_are_erased(
    tamis: Tamis, sales: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("tamis_api.jobs.MAX_WAITING", 4)
    awa = tamis.key()
    done, waiting, queued, kept = (
        tamis.send(awa, sales + bytes([10] * i), mode=mode).json()["id"]
        for i, mode in enumerate(("auto", "review", "auto", "auto"))
    )
    tamis.sql("UPDATE jobs SET queued_at = now() + interval '1 hour' WHERE id = %s", queued)
    tamis.sql("UPDATE jobs SET status = 'failed', error_code = 'x' WHERE id = %s", queued)
    tamis.work()
    tamis.sql(
        "INSERT INTO job_reviews (job_id, kind, answer) VALUES (%s, 'types', '{\"a\": 1}')", done
    )
    assert purge(tamis) == {**NOTHING, "expired": 0, "rows": 0}

    tamis.sql("UPDATE jobs SET expires_at = now() WHERE id <> %s", kept)
    assert purge(tamis)["expired"] == 3
    assert [f.name for f in tamis.folder.glob("jobs/*")] == [kept]
    assert tamis.sql("SELECT count(*) FROM job_reviews") == [(0,)]
    rows = tamis.sql("SELECT status, files_deleted_at IS NULL FROM jobs WHERE id <> %s", kept)
    assert rows == [("expired", False)] * 3
    # La fiche reste visible ; l'analyse gardée fonctionne toujours.
    assert tamis.http.get(f"/v1/jobs/{waiting}", headers=awa).json()["status"] == "expired"
    assert tamis.http.get(f"/v1/jobs/{kept}/result", headers=awa).status_code == 200
    assert purge(tamis)["expired"] == 0


def test_failed_deletion_is_retried(
    tamis: Tamis, sales: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    awa = tamis.key()
    broken, other = (tamis.send(awa, sales + b"\n" * i).json()["id"] for i in range(2))
    tamis.sql("UPDATE jobs SET expires_at = now()")
    real = storage.LocalStorage.delete

    def sometimes(self: storage.LocalStorage, job: Any) -> None:
        if str(job) == broken:
            raise OSError
        real(self, job)

    monkeypatch.setattr(storage.LocalStorage, "delete", sometimes)
    first = purge(tamis)
    assert (first["expired"], first["failures"]) == (1, 1)
    assert tamis.sql("SELECT id::text FROM jobs WHERE files_deleted_at IS NULL") == [(broken,)]
    monkeypatch.undo()
    second = purge(tamis)
    assert (second["expired"], second["failures"]) == (1, 0)
    assert not list(tamis.folder.glob("jobs/*"))
    assert other != broken


def test_orphans(tamis: Tamis, sales: bytes) -> None:
    lost, recent = str(uuid4()), str(uuid4())
    for name, days in ((lost, 2), (recent, 0), ("autre-chose", 30)):
        _folder(tamis, name, days)
    # Aucun client : la base n'est pas la bonne, ou n'est pas encore restaurée.
    assert purge(tamis)["orphans"] == 0
    known = tamis.send(tamis.key(), sales).json()["id"]
    for file in (tamis.folder / "jobs" / known).iterdir():
        os.utime(file, (0, 0))
    assert purge(tamis)["orphans"] == 1
    assert {f.name for f in tamis.folder.glob("jobs/*")} == {recent, "autre-chose", known}


def test_old_rows(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    old, recent = (tamis.send(awa, sales + b"\n" * i).json()["id"] for i in range(2))
    tamis.sql("UPDATE jobs SET expires_at = now()")
    tamis.sql("UPDATE jobs SET created_at = now() - interval '91 days' WHERE id = %s", old)
    tamis.sql("UPDATE usage_daily SET day = day - 91")
    tamis.sql("INSERT INTO usage_daily (client_id, jobs) SELECT id, 3 FROM clients")
    tamis.sql(
        "INSERT INTO login_failures (ip_hash, failed_at)"
        " VALUES ('a', now()), ('b', now() - interval '25 hours')"
    )
    tamis.sql(
        "INSERT INTO file_tokens (token_hash, client_id, expires_at)"
        " SELECT sha256(n::text::bytea), id, now() + n * interval '1 minute'"
        " FROM clients, (VALUES (-1), (1)) v (n)"
    )
    assert purge(tamis) == {**NOTHING, "expired": 2, "rows": 4}
    assert tamis.sql("SELECT id::text FROM jobs") == [(recent,)]
    assert tamis.sql("SELECT jobs FROM usage_daily") == [(3,)]
    for table in ("login_failures", "file_tokens"):
        assert tamis.sql(f"SELECT count(*) FROM {table}") == [(1,)]  # noqa: S608


def test_folders_of_the_bucket() -> None:
    """Le bucket range tout à plat : les dossiers se lisent dans les noms, page par page."""
    job, early, late = uuid4(), datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 1, 2, tzinfo=UTC)
    asked = []

    class Bucket:
        def get_paginator(self, _: str) -> Any:
            return self

        def paginate(self, **options: str) -> Any:
            asked.append(options)
            yield {"Contents": [{"Key": f"jobs/{job}/source", "LastModified": late}]}
            yield {"Contents": [{"Key": f"jobs/{job}/raw.parquet", "LastModified": early}]}
            yield {"Contents": [{"Key": "jobs/notes.txt", "LastModified": early}]}
            yield {}

    s3 = object.__new__(storage.S3Storage)
    s3._bucket, s3._s3 = "essai", Bucket()
    assert s3.folders() == {job: late}
    assert asked == [{"Bucket": "essai", "Prefix": "jobs/"}]


def test_waiting_requests_are_counted_without_a_name(tamis: Tamis) -> None:
    tamis.sql(
        "INSERT INTO key_requests (name, email, reason, created_at) VALUES"
        " ('A', 'a@exemple.test', 'Mes ventes', now()),"
        " ('B', 'b@exemple.test', 'Mes ventes', now() - interval '3 days'),"
        " ('C', 'c@exemple.test', 'Mes ventes', now() - interval '61 days')"
    )
    tamis.sql(
        "INSERT INTO messages (name, email, body, created_at) VALUES"
        " ('A', 'a@exemple.test', 'Bonjour', now()),"
        " ('C', 'c@exemple.test', 'Bonjour', now() - interval '61 days')"
    )
    counted = {"requests": 2, "new_requests": 1, "messages": 1, "new_messages": 1}
    assert purge(tamis) == {**NOTHING, "expired": 0, "rows": 2, **counted}
