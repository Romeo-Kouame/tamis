"""Commentaires sous une analyse partagée, si la personne qui partage l'a permis."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Request

from tamis_api.access import Anyone, Client, RelayOnly, Services, Shared, address, limit
from tamis_api.database import Connection
from tamis_api.errors import ApiError, not_found
from tamis_api.jobs import completed
from tamis_api.schemas import Comment, NewComment, Reply
from tamis_api.security import SECRET, SHARE_PREFIX, digest

MOST = 50  # par analyse
LIST = (
    "SELECT id, author, body, created_at FROM share_comments WHERE job_id = %s"
    " ORDER BY created_at, id"
)
router = APIRouter(include_in_schema=False)


def comments_of(db: Connection, job: UUID) -> list[Comment]:
    return [Comment(**row) for row in db.execute(LIST, [job]).fetchall()]


def _add(db: Connection, job: UUID, author: str | None, body: str) -> None:
    db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 9))", [str(job)])
    count = db.execute(
        "SELECT count(*) AS n FROM share_comments WHERE job_id = %s", [job]
    ).fetchall()[0]["n"]
    if count >= MOST:
        raise ApiError(409, "comments_full", f"{MOST} commentaires au plus par analyse.")
    db.execute(
        "INSERT INTO share_comments (job_id, author, body) VALUES (%s, %s, %s)", [job, author, body]
    )


@router.post("/shared/comments", dependencies=[RelayOnly])
def comment(sent: NewComment, request: Request, shared: Shared) -> list[Comment]:
    """Par qui a le lien, sans compte. Le nom est celui que la personne se donne."""
    limit(shared.comments, address(request, shared.settings))
    if not sent.token.startswith(SHARE_PREFIX) or not SECRET.fullmatch(sent.token):
        raise not_found()
    with shared.database.system() as db:
        row = db.execute(
            "SELECT j.id, j.client_id, s.comments FROM shares s JOIN jobs j ON j.id = s.job_id"
            " JOIN clients c ON c.id = j.client_id WHERE s.token_hash = %s AND s.expires_at > now()"
            " AND j.status = 'completed' AND j.files_deleted_at IS NULL AND c.revoked_at IS NULL",
            [digest(sent.token)],
        ).fetchone()
        if row is None:
            raise not_found()
        if not row["comments"]:
            raise ApiError(403, "comments_closed", "Les commentaires sont fermés sur ce résultat.")
        if not sent.website:
            _add(db, row["id"], sent.name, sent.body)
            # Un seul avis non lu par analyse : dix commentaires ne remplissent pas la cloche.
            db.execute(
                "INSERT INTO notices (client_id, kind, job_id) SELECT %(client)s, 'comment',"
                " %(job)s WHERE NOT EXISTS (SELECT 1 FROM notices WHERE job_id = %(job)s"
                " AND kind = 'comment' AND read_at IS NULL)",
                {"client": row["client_id"], "job": row["id"]},
            )
        return comments_of(db, row["id"])


@router.get("/jobs/{job_id}/comments")
def list_comments(job_id: UUID, client: Anyone, shared: Shared) -> list[Comment]:
    completed(shared, client, job_id)
    with shared.database.client(client.id) as db:
        return comments_of(db, job_id)


@router.post("/jobs/{job_id}/comments")
def reply(job_id: UUID, sent: Reply, client: Anyone, shared: Shared) -> list[Comment]:
    return _change(shared, client, job_id, lambda db: _add(db, job_id, None, sent.body))


@router.delete("/jobs/{job_id}/comments/{comment_id}")
def delete_comment(job_id: UUID, comment_id: UUID, client: Anyone, shared: Shared) -> list[Comment]:
    def erase(db: Connection) -> None:
        if not db.execute(
            "DELETE FROM share_comments WHERE id = %s AND job_id = %s", [comment_id, job_id]
        ).rowcount:
            raise not_found()

    return _change(shared, client, job_id, erase)


def _change(shared: Services, client: Client, job: UUID, action: Any) -> list[Comment]:
    completed(shared, client, job)
    with shared.database.client(client.id) as db:
        action(db)
        return comments_of(db, job)
