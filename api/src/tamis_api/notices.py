"""Les avis montrés dans l'espace de chacun : nombre d'analyses, suppression, commentaires…"""

from uuid import UUID

from fastapi import APIRouter

from tamis_api.access import Member, Owner, RelayOnly, Shared
from tamis_api.errors import not_found
from tamis_api.schemas import MailChoice, NewQuota, Notice, QuotaChange

MOST = 20  # avis montrés
router = APIRouter(include_in_schema=False)


@router.post("/accounts/{account_id}/quota", dependencies=[RelayOnly])
def set_quota(account_id: UUID, asked: NewQuota, owner: Owner, shared: Shared) -> QuotaChange:
    """L'adresse est rendue au serveur du site, qui envoie l'e-mail. Même nombre : aucun avis."""
    with shared.database.client(owner.id) as db:
        row = db.execute(
            "SELECT id, email, daily_quota FROM clients WHERE id = %s AND kind = 'account'"
            " FOR UPDATE",
            [account_id],
        ).fetchone()
        if row is None:
            raise not_found()
        db.execute(
            "UPDATE clients SET daily_quota = %s WHERE id = %s", [asked.daily_quota, account_id]
        )
    before, changed = row["daily_quota"], row["daily_quota"] != asked.daily_quota
    with shared.database.system() as db:
        if changed:
            db.execute(
                "INSERT INTO notices (client_id, kind, before, after)"
                " SELECT id, 'quota', %s, %s FROM clients WHERE id = %s",
                [before, asked.daily_quota, account_id],
            )
        wanted = db.execute(
            "SELECT mail_notices AND revoked_at IS NULL AS mail FROM clients WHERE id = %s",
            [account_id],
        ).fetchone()
    return QuotaChange(
        email=row["email"], before=before, after=asked.daily_quota,
        mail=changed and bool(wanted and wanted["mail"]),
    )  # fmt: skip


@router.get("/notices")
def list_notices(member: Member, shared: Shared) -> list[Notice]:
    with shared.database.client(member.id) as db:
        rows = db.execute(
            "SELECT id, kind, before, after, job_id, due, detail, created_at,"
            " read_at IS NOT NULL AS read FROM notices ORDER BY created_at DESC, id LIMIT %s",
            [MOST],
        ).fetchall()
    return [Notice(**row) for row in rows]


@router.post("/notices/read", status_code=204)
def read_notices(member: Member, shared: Shared) -> None:
    with shared.database.client(member.id) as db:
        db.execute("UPDATE notices SET read_at = now() WHERE read_at IS NULL")


@router.post("/notices/mail", status_code=204)
def choose_mail(asked: MailChoice, member: Member, shared: Shared) -> None:
    with shared.database.system() as db:
        db.execute(
            "UPDATE clients SET mail_notices = coalesce(%s, mail_notices),"
            " mail_jobs = coalesce(%s, mail_jobs) WHERE id = %s",
            [asked.mail, asked.jobs, member.id],
        )
