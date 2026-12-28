"""Annonces aux inscrits : écrites par le propriétaire, envoyées par petits lots par le site.

Chaque inscrit est marqué avant l'envoi : une page rechargée au mauvais moment ne lui écrit pas
deux fois. Les adresses ne vont jamais au navigateur.
"""

from typing import Any
from uuid import UUID

from fastapi import APIRouter
from psycopg.errors import UniqueViolation

from tamis_api.access import Owner, RelayOnly, Shared
from tamis_api.database import Connection
from tamis_api.errors import ApiError, not_found
from tamis_api.schemas import Mailing, MailingBatch, MailingReport, NewMailing

PER_BATCH = 5
PER_DAY = 100  # la boîte gratuite envoie aussi les codes de connexion
# Une inscription arrivée après l'annonce attend la suivante : le total ne bouge pas en route.
TO_WRITE = (
    " FROM subscribers s WHERE s.last_mailing IS DISTINCT FROM %(id)s"
    " AND s.created_at <= (SELECT created_at FROM mailings WHERE id = %(id)s)"
)
router = APIRouter(prefix="/mailings", include_in_schema=False)


def _view(db: Connection, row: dict[str, Any]) -> Mailing:
    left = 0
    if row["finished_at"] is None:
        left = db.execute("SELECT count(*) AS n" + TO_WRITE, {"id": row["id"]}).fetchall()[0]["n"]
    return Mailing(**row, left=left)


def _today(db: Connection) -> int:
    count: int = db.execute(
        "SELECT count(*) AS n FROM subscribers WHERE mailed_at > now() - interval '1 day'"
    ).fetchall()[0]["n"]
    return count


@router.get("")
def list_mailings(owner: Owner, shared: Shared) -> list[Mailing]:
    with shared.database.client(owner.id) as db:
        rows = db.execute("SELECT * FROM mailings ORDER BY created_at DESC LIMIT 10").fetchall()
        return [_view(db, row) for row in rows]


@router.post("", status_code=201)
def create_mailing(new: NewMailing, owner: Owner, shared: Shared) -> Mailing:
    try:
        with shared.database.client(owner.id) as db:
            row = db.execute(
                "INSERT INTO mailings (subject, body) VALUES (%s, %s) RETURNING *",
                [new.subject, new.body],
            ).fetchall()[0]
            return _view(db, row)
    except UniqueViolation:
        message = "Une annonce est déjà en cours. Finissez-la ou arrêtez-la d'abord."
        raise ApiError(409, "mailing_open", message) from None


@router.post("/{mailing_id}/next", dependencies=[RelayOnly])
def next_batch(mailing_id: UUID, owner: Owner, shared: Shared) -> MailingBatch:
    """Le lot suivant, pour le serveur du site. Vide : terminé, ou la suite est pour demain."""
    del owner
    with shared.database.system() as db:
        row = db.execute(
            "SELECT * FROM mailings WHERE id = %s AND finished_at IS NULL FOR UPDATE", [mailing_id]
        ).fetchone()
        if row is None:
            raise not_found()
        room = min(PER_BATCH, PER_DAY - _today(db))
        found = db.execute(
            "UPDATE subscribers SET last_mailing = %(id)s, mailed_at = now()"  # noqa: S608
            " WHERE email IN (SELECT s.email"
            + TO_WRITE
            + " ORDER BY s.created_at, s.email LIMIT %(room)s)"
            " RETURNING email",
            {"id": mailing_id, "room": max(0, room)},
        ).fetchall()
        view = _view(db, row)
        if not view.left and not found:
            db.execute("UPDATE mailings SET finished_at = now() WHERE id = %s", [mailing_id])
    return MailingBatch(
        subject=row["subject"], body=row["body"], emails=[one["email"] for one in found],
        left=view.left, tomorrow=room <= 0 and view.left > 0,
    )  # fmt: skip


@router.post("/{mailing_id}/report", dependencies=[RelayOnly])
def report(mailing_id: UUID, done: MailingReport, owner: Owner, shared: Shared) -> Mailing:
    del owner
    with shared.database.system() as db:
        db.execute(
            "UPDATE mailings SET sent = sent + %s, failed = failed + %s WHERE id = %s",
            [done.sent, done.failed, mailing_id],
        )
        row = db.execute("SELECT * FROM mailings WHERE id = %s", [mailing_id]).fetchone()
        if row is None:
            raise not_found()
        view = _view(db, row)
        if not view.left and row["finished_at"] is None:
            row = db.execute(
                "UPDATE mailings SET finished_at = now() WHERE id = %s RETURNING *", [mailing_id]
            ).fetchall()[0]
            view = _view(db, row)
    return view


@router.delete("/{mailing_id}", status_code=204)
def delete_mailing(mailing_id: UUID, owner: Owner, shared: Shared) -> None:
    """Arrête celle qui est en cours, ou efface une ancienne. Ce qui est parti est parti."""
    with shared.database.client(owner.id) as db:
        if not db.execute("DELETE FROM mailings WHERE id = %s", [mailing_id]).rowcount:
            raise not_found()
