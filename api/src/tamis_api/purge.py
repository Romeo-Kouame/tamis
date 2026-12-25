"""Purge quotidienne, demandée par GitHub Actions : Railway n'offre pas de tâches planifiées.

Durées de conservation : docs/05-SCHEMA-BACKEND.md, section 8.
"""

import hmac
import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials

from tamis_api.access import Services, Shared, bearer, unauthorized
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
    "DELETE FROM file_tokens WHERE expires_at < now()",
    "DELETE FROM login_failures WHERE failed_at < now() - interval '1 day'",
)
router = APIRouter()


@router.post("/maintenance/purge", include_in_schema=False)
def purge_now(
    shared: Shared,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Purge:
    expected = shared.settings.maintenance_token
    given = credentials.credentials if credentials else ""
    if not expected or not hmac.compare_digest(given.encode(), expected.encode()):
        raise unauthorized()
    done = purge(shared)
    write(log, "purge", **done.model_dump())
    return done


def purge(shared: Services) -> Purge:
    """Un effacement qui échoue n'arrête pas les autres : il sera retenté le lendemain."""
    done = Purge(expired=0, orphans=0, rows=0, failures=0)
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
    return done
