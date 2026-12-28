"""Purge quotidienne, demandée par GitHub Actions : Railway n'offre pas de tâches planifiées.

Durées de conservation : docs/05-SCHEMA-BACKEND.md, section 8.
"""

import logging
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter

from tamis_api.access import MaintenanceOnly, Services, Shared
from tamis_api.letters import post_letter
from tamis_api.logs import log_failure, write
from tamis_api.schemas import Purge

log = logging.getLogger("tamis")

# Un envoi en cours pose son fichier avant sa ligne : un dossier récent n'est pas un orphelin.
ORPHAN_AGE = timedelta(days=1)
OLD_ROWS = (
    "DELETE FROM jobs WHERE files_deleted_at IS NOT NULL"
    " AND created_at < now() - interval '90 days'",
    "DELETE FROM usage_daily WHERE day < (now() AT TIME ZONE 'UTC')::date - 90",
    "DELETE FROM llm_usage_daily WHERE day < (now() AT TIME ZONE 'UTC')::date - 90",
    "DELETE FROM sessions WHERE expires_at < now()",
    "DELETE FROM passkey_challenges WHERE expires_at < now()",
    "DELETE FROM visitors WHERE day < (now() AT TIME ZONE 'UTC')::date",
    "DELETE FROM shares WHERE expires_at < now()",
    "DELETE FROM key_requests WHERE created_at < now() - interval '60 days'",
    "DELETE FROM messages WHERE created_at < now() - interval '60 days'",
    "DELETE FROM file_tokens WHERE expires_at < now()",
    "DELETE FROM letters WHERE created_at < now() - interval '30 days'",
    "DELETE FROM login_tickets WHERE expires_at < now()",
    # Commencée puis abandonnée : le secret n'a jamais servi.
    "DELETE FROM second_factors WHERE confirmed_at IS NULL"
    " AND created_at < now() - interval '1 day'",
    "DELETE FROM status_checks WHERE at < now() - interval '90 days'",
    "DELETE FROM mailings WHERE created_at < now() - interval '1 year'",
    "DELETE FROM login_codes WHERE created_at < now() - interval '1 day'",
    "DELETE FROM open_questions WHERE created_at < now() - interval '60 days'",
    "DELETE FROM answers_daily WHERE day < (now() AT TIME ZONE 'UTC')::date - 90",
    "DELETE FROM answer_votes WHERE day < (now() AT TIME ZONE 'UTC')::date - 90",
    "DELETE FROM browser_errors WHERE last_seen < now() - interval '30 days'",
    "DELETE FROM announcements WHERE ends_at < now() - interval '30 days'",
    "DELETE FROM recipes WHERE updated_at < now() - interval '1 year'",
    "DELETE FROM followups WHERE updated_at < now() - interval '1 year'",
    "DELETE FROM goals WHERE updated_at < now() - interval '1 year'",
    "DELETE FROM notices WHERE created_at < now() - interval '90 days'",
    "DELETE FROM accounts_daily WHERE day < (now() AT TIME ZONE 'UTC')::date - 90",
    # Un compte oublié pendant un an disparaît. Ses analyses sont parties depuis longtemps.
    "DELETE FROM clients c WHERE kind = 'account' AND last_used_at < now() - interval '1 year'"
    " AND NOT EXISTS (SELECT 1 FROM jobs j WHERE j.client_id = c.id)",
    "DELETE FROM login_failures WHERE failed_at < now() - interval '1 day'",
)
router = APIRouter()


@router.post("/maintenance/purge", include_in_schema=False, dependencies=[MaintenanceOnly])
def purge_now(shared: Shared) -> Purge:
    done = purge(shared)
    remind(shared)
    shared.dispatcher.postman.deliver()
    write(log, "purge", **done.model_dump())
    return done


def remind(shared: Services) -> int:
    """Un seul avis par personne, un ou deux jours avant, pour toutes ses analyses qui partent."""
    with shared.database.system() as db:
        rows = db.execute(
            "WITH soon AS (UPDATE jobs j SET reminded_at = now() FROM clients c"
            "  WHERE c.id = j.client_id AND c.kind <> 'key' AND c.revoked_at IS NULL"
            "  AND j.status = 'completed' AND j.files_deleted_at IS NULL"
            "  AND j.reminded_at IS NULL AND j.expires_at > now()"
            "  AND j.expires_at < now() + interval '48 hours'"
            "  RETURNING j.client_id, j.expires_at)"
            " SELECT client_id, count(*)::int AS count, min(expires_at) AS due FROM soon"
            " GROUP BY client_id"
        ).fetchall()
        for row in rows:
            db.execute(
                "INSERT INTO notices (client_id, kind, after, due) VALUES (%s, 'expiry', %s, %s)",
                [row["client_id"], row["count"], row["due"]],
            )
            post_letter(db, row["client_id"], "expiry", count=row["count"], due=row["due"])
    return len(rows)


def purge(shared: Services) -> Purge:
    """Un effacement qui échoue n'arrête pas les autres : il sera retenté le lendemain."""
    done = Purge(
        expired=0, orphans=0, rows=0, failures=0,
        requests=0, new_requests=0, messages=0, new_messages=0, errors=0, new_errors=0,
    )  # fmt: skip
    with shared.database.system() as db:
        late = db.execute(
            "SELECT id FROM jobs WHERE files_deleted_at IS NULL AND expires_at <= now()"
        ).fetchall()
    for job in (row["id"] for row in late):
        try:
            shared.dispatcher.cancel(job)
            shared.storage.delete(job)
            with shared.database.system() as db:
                db.execute("DELETE FROM job_reviews WHERE job_id = %s", [job])
                db.execute("DELETE FROM share_comments WHERE job_id = %s", [job])
                db.execute(
                    "UPDATE jobs SET status = 'expired', waiting_for = NULL,"
                    " files_deleted_at = now() WHERE id = %s",
                    [job],
                )
            done.expired += 1
        except Exception as error:
            done.failures += 1
            log_failure(log, error, during="purge", job_id=str(job))

    # Dossiers lus avant les lignes : une analyse créée entre les deux garde ses fichiers.
    limit = datetime.now(UTC) - ORPHAN_AGE
    old = [job for job, changed in shared.storage.folders().items() if changed < limit]
    with shared.database.system() as db:
        # Une base vide est une base perdue ou mal réglée : ses fichiers ne sont pas des orphelins.
        ready = db.execute("SELECT 1 FROM clients LIMIT 1").fetchone()
        known = db.execute(
            "SELECT id FROM jobs WHERE id = ANY(%s) AND files_deleted_at IS NULL", [old]
        ).fetchall()
    for job in set(old) - {row["id"] for row in known} if ready else ():
        try:
            shared.storage.delete(job)
            done.orphans += 1
        except Exception as error:
            done.failures += 1
            log_failure(log, error, during="purge", job_id=str(job))

    with shared.database.system() as db:
        done.rows = sum(db.execute(query).rowcount for query in OLD_ROWS)
        # La tâche qui appelle cette purge prévient le propriétaire. Elle ne voit que ces nombres.
        requests, messages, errors = (
            db.execute(
                f"SELECT count(*) AS n, count(*) FILTER (WHERE {arrival}"  # noqa: S608
                f" > now() - interval '26 hours') AS recent FROM {table}"
            ).fetchall()[0]
            for table, arrival in (
                ("key_requests", "created_at"),
                ("messages", "created_at"),
                ("browser_errors", "first_seen"),
            )
        )
    done.requests, done.new_requests = requests["n"], requests["recent"]
    done.messages, done.new_messages = messages["n"], messages["recent"]
    done.errors, done.new_errors = errors["n"], errors["recent"]
    return done
