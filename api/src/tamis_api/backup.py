"""Sauvegarde quotidienne de la base, chiffrée avant d'être rangée.

Le serveur n'a que la clé publique : il ferme les sauvegardes sans pouvoir les rouvrir. La clé
privée reste chez le propriétaire. Contenu : une archive zip, un fichier CSV par table.
"""

import io
import json
import logging
import zipfile
from datetime import UTC, datetime, timedelta

import psycopg
from fastapi import APIRouter, Response
from psycopg import sql
from pyrage import decrypt, encrypt, x25519

from tamis_api.access import MaintenanceOnly, Shared
from tamis_api.database import Connection
from tamis_api.errors import ApiError, not_found
from tamis_api.logs import write
from tamis_api.schemas import Backup

log = logging.getLogger("tamis")

KEPT = timedelta(days=14)
SUFFIX = ".zip.age"
# Dans l'ordre de restauration. Sessions, jetons, liens de partage et échecs de connexion ne sont
# pas gardés : ils ne servent plus après une panne. Les demandes de clé non plus : une adresse
# effacée doit l'être partout.
TABLES = (
    "clients", "schedules", "jobs", "job_reviews", "recipes", "goals", "usage_daily",
    "llm_usage_daily", "visits_daily", "events_daily", "visits_sources",
)  # fmt: skip
router = APIRouter(prefix="/maintenance/backup", include_in_schema=False)


def _name(at: datetime) -> str:
    return f"{at:%Y-%m-%dT%H-%M-%S}{SUFFIX}"


@router.post("", dependencies=[MaintenanceOnly])
def back_up(shared: Shared) -> Backup:
    if not shared.settings.backup_public_key:
        raise ApiError(503, "no_backup_key", "La clé publique de sauvegarde n'est pas réglée.")
    with shared.database.system() as db:
        content, rows = export(db)
    if not rows["clients"]:
        raise ApiError(409, "empty_database", "Base sans aucun client : rien n'a été sauvegardé.")
    key = x25519.Recipient.from_str(shared.settings.backup_public_key)
    closed, now = encrypt(content, [key]), datetime.now(UTC)
    shared.storage.save_backup(_name(now), closed)
    # Les anciennes ne partent qu'après l'arrivée de la nouvelle.
    names = shared.storage.backups()
    old = [name for name in names if name < _name(now - KEPT)]
    for name in old:
        shared.storage.delete_backup(name)
    done = Backup(bytes=len(closed), kept=len(names) - len(old))
    write(log, "sauvegarde", **done.model_dump())
    return done


@router.get("", dependencies=[MaintenanceOnly])
def latest(shared: Shared) -> Response:
    """La plus récente, toujours chiffrée. Fonctionne même si la base est perdue."""
    if not (names := shared.storage.backups()):
        raise not_found()
    return Response(
        shared.storage.read_backup(names[-1]),
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{names[-1]}"'},
    )


def export(db: Connection) -> tuple[bytes, dict[str, int]]:
    # Toutes les tables sont lues au même instant.
    db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
    db.execute("SET LOCAL timezone = 'UTC'")
    archive, rows = io.BytesIO(), {}
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as file:
        for table in TABLES:
            name = sql.Identifier(table)
            with (
                file.open(f"{table}.csv", "w") as target,
                db.cursor().copy(
                    sql.SQL("COPY {} TO STDOUT (FORMAT csv, HEADER)").format(name)
                ) as source,
            ):
                for block in source:
                    target.write(block)
            count = db.execute(sql.SQL("SELECT count(*) AS n FROM {}").format(name)).fetchall()
            rows[table] = count[0]["n"]
        about = {"created_at": datetime.now(UTC).isoformat(timespec="seconds"), "rows": rows}
        file.writestr("infos.json", json.dumps(about))
    return archive.getvalue(), rows


def restore(db: psycopg.Connection, closed: bytes, private_key: str) -> dict[str, int]:
    """Remplit une base neuve, déjà migrée. Refuse une base qui contient des lignes."""
    content = decrypt(closed, [x25519.Identity.from_str(private_key)])
    with zipfile.ZipFile(io.BytesIO(content)) as file:
        rows: dict[str, int] = json.loads(file.read("infos.json"))["rows"]
        for table in TABLES:
            if _count(db, table):
                raise ValueError(f"La table « {table} » n'est pas vide. Rien n'a été changé.")
        for table in rows:  # une sauvegarde ancienne peut ignorer une table récente
            text = file.read(f"{table}.csv")
            columns = text.split(b"\n", 1)[0].decode().split(",")
            into = sql.SQL("COPY {} ({}) FROM STDIN (FORMAT csv, HEADER)").format(
                sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, columns))
            )
            with db.cursor().copy(into) as target:
                target.write(text)
            if (found := _count(db, table)) != rows[table]:
                raise ValueError(f"« {table} » : {found} lignes au lieu de {rows[table]}.")
    return rows


def _count(db: psycopg.Connection, table: str) -> int:
    row = db.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))).fetchone()
    return int(row[0]) if row else 0
