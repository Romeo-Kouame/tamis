"""Relire une feuille Google Sheets chaque semaine et l'analyser, sans que personne ne l'envoie.

Railway n'offre pas de tâches planifiées : GitHub Actions appelle l'API chaque nuit, qui lance ce
qui est dû. Seuls les liens Google sont acceptés : garder l'accès à une base serait plus risqué.
"""

import logging
import tempfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool

from tamis_api.access import Client, MaintenanceOnly, Member, Services, Shared, limit
from tamis_api.errors import ApiError, invalid, not_found
from tamis_api.jobs import register
from tamis_api.letters import post_letter
from tamis_api.links import export_path, fetch
from tamis_api.logs import log_failure, write
from tamis_api.schemas import JobOptions, NewSchedule, Pause, Schedule, ScheduleRun
from tamis_api.security import open_sealed, seal

log = logging.getLogger("tamis")
MOST = 3  # par compte
MAX_SCHEDULES = 60  # en tout : l'offre gratuite a ses limites
MAX_FAILURES = 3  # d'affilée ; ensuite, la planification s'arrête et le dit
AWAY_DAYS = 60  # sans visite, relire les données de quelqu'un n'a plus de sens
PER_CALL = 4  # la file n'a que cinq places
LATER = {"server_busy", "quota_reached", "site_quota_reached"}  # la faute de personne : à retenter
VIEW = (
    "SELECT s.id, s.name, s.objective, s.ai_enabled AS ai, s.weekday, s.next_run, s.last_error,"
    " s.paused, s.created_at, j.id AS last_job, j.created_at AS last_run FROM schedules s"
    " LEFT JOIN LATERAL (SELECT id, created_at FROM jobs WHERE schedule_id = s.id"
    "  ORDER BY created_at DESC LIMIT 1) j ON true"
)
router = APIRouter(include_in_schema=False)


def _next(weekday: int, today: date) -> date:
    """Le prochain jour choisi. Jamais aujourd'hui : la nuit de lecture est déjà passée."""
    return today + timedelta(days=(weekday - today.isoweekday() - 1) % 7 + 1)


def _today() -> date:
    return datetime.now(UTC).date()


@router.get("/schedules")
def list_schedules(member: Member, shared: Shared) -> list[Schedule]:
    with shared.database.client(member.id) as db:
        rows = db.execute(VIEW + " ORDER BY s.created_at, s.id").fetchall()
    return [Schedule(**row) for row in rows]


@router.post("/schedules", status_code=201)
async def create_schedule(asked: NewSchedule, member: Member, shared: Shared) -> Schedule:
    """La feuille est lue une fois tout de suite : un lien qui ne marche pas se voit ici."""
    limit(shared.sheets, str(member.id))
    path = export_path(asked.url.strip())
    if path is None:
        raise invalid("url", "Ce lien n'est pas celui d'une feuille Google Sheets.")
    async with shared.uploads:
        await run_in_threadpool(fetch, path)
    return await run_in_threadpool(_create, shared, member, asked, path)


def _create(shared: Services, member: Client, asked: NewSchedule, path: str) -> Schedule:
    with shared.database.system() as db:
        everyone = db.execute(
            "SELECT count(*) AS n FROM schedules WHERE paused IS NULL"
        ).fetchall()[0]["n"]
    if everyone >= MAX_SCHEDULES:
        message = "Toutes les places de planification sont prises pour le moment."
        raise ApiError(429, "schedules_full", message, {"Retry-After": "86400"})
    with shared.database.client(member.id) as db:
        db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 7))", [str(member.id)])
        if db.execute("SELECT count(*) AS n FROM schedules").fetchall()[0]["n"] >= MOST:
            message = f"{MOST} planifications au plus. Supprimez-en une d'abord."
            raise ApiError(409, "too_many_schedules", message)
        created = db.execute(
            "INSERT INTO schedules (client_id, name, link, objective, ai_enabled, weekday,"
            " next_run) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
            [
                member.id, asked.name, seal(shared.settings, path), asked.objective or None,
                asked.ai, asked.weekday, _next(asked.weekday, _today()),
            ],
        ).fetchall()[0]["id"]  # fmt: skip
        row = db.execute(VIEW + " WHERE s.id = %s", [created]).fetchall()[0]
    return Schedule(**row)


@router.post("/schedules/{schedule_id}/pause")
def pause_schedule(schedule_id: UUID, asked: Pause, member: Member, shared: Shared) -> Schedule:
    with shared.database.client(member.id) as db:
        row = db.execute("SELECT weekday FROM schedules WHERE id = %s", [schedule_id]).fetchone()
        if row is None:
            raise not_found()
        db.execute(
            "UPDATE schedules SET paused = %s, failures = 0, next_run = %s WHERE id = %s",
            ["asked" if asked.paused else None, _next(row["weekday"], _today()), schedule_id],
        )
        return Schedule(**db.execute(VIEW + " WHERE s.id = %s", [schedule_id]).fetchall()[0])


@router.delete("/schedules/{schedule_id}", status_code=204)
def delete_schedule(schedule_id: UUID, member: Member, shared: Shared) -> None:
    """Le lien est effacé avec elle. Les analyses déjà faites restent jusqu'à leur date."""
    with shared.database.client(member.id) as db:
        if not db.execute("DELETE FROM schedules WHERE id = %s", [schedule_id]).rowcount:
            raise not_found()


# --- La nuit ---


@router.post("/maintenance/schedules", dependencies=[MaintenanceOnly])
def run_due(shared: Shared) -> ScheduleRun:
    """Quelques-unes à la fois. « waiting » dit s'il faut rappeler un peu plus tard."""
    done = ScheduleRun(started=0, failed=0, waiting=0)
    with shared.database.system() as db:
        away = db.execute(
            "UPDATE schedules s SET paused = 'away' FROM clients c WHERE c.id = s.client_id"
            " AND s.paused IS NULL AND coalesce(c.last_used_at, c.created_at)"
            " < now() - make_interval(days => %s) RETURNING s.id, s.client_id",
            [AWAY_DAYS],
        ).fetchall()
        for row in away:
            _tell(db, row["client_id"], "away")
        due = db.execute(
            "SELECT s.id, s.name, s.link, s.objective, s.ai_enabled, s.weekday, s.failures,"
            " s.next_run, c.id AS client, c.kind, c.name AS client_name, c.daily_quota, c.email"
            " FROM schedules s JOIN clients c ON c.id = s.client_id WHERE s.paused IS NULL"
            " AND s.next_run <= (now() AT TIME ZONE 'UTC')::date AND c.revoked_at IS NULL"
            " ORDER BY s.next_run, s.created_at"
        ).fetchall()
    for row in due[:PER_CALL]:
        code = _run(shared, row)
        if code in LATER:
            done.waiting += 1
        elif code:
            done.failed += 1
        else:
            done.started += 1
    done.waiting += len(due[PER_CALL:])
    write(log, "planifications", **done.model_dump())
    return done


def _run(shared: Services, row: dict[str, Any]) -> str | None:
    """Rend le code de ce qui a manqué, ou None si l'analyse est lancée."""
    client = Client(row["client"], row["kind"], row["client_name"], row["daily_quota"])
    code = None
    try:
        found = fetch(open_sealed(shared.settings, row["link"]))
        options = JobOptions(objective=row["objective"] or "", mode="auto", ai=row["ai_enabled"])
        with tempfile.TemporaryDirectory(prefix="tamis-plan-") as folder:
            path = Path(folder) / "source"
            path.write_bytes(found.content)
            # La même nuit relancée ne crée pas une deuxième analyse.
            key = f"plan-{row['id']}-{row['next_run']}"
            register(shared, client, [path], [found.name], options, key, row["id"])
    except ApiError as error:
        code = error.code
    except Exception as error:
        log_failure(log, error, during="planification")
        code = "internal"
    if code in LATER:
        return code
    failures = row["failures"] + 1 if code else 0
    with shared.database.system() as db:
        db.execute(
            "UPDATE schedules SET next_run = %s, failures = %s, last_error = %s, paused = %s"
            " WHERE id = %s",
            [
                _next(row["weekday"], _today()), failures, code,
                "failures" if failures >= MAX_FAILURES else None, row["id"],
            ],
        )  # fmt: skip
        if code:
            _tell(db, row["client"], "failures" if failures >= MAX_FAILURES else "failed")
    if code:
        shared.dispatcher.postman.wake()
    return code


def _tell(db: Any, client: UUID, what: str) -> None:
    db.execute(
        "INSERT INTO notices (client_id, kind, detail) VALUES (%s, 'schedule', %s)", [client, what]
    )
    if what != "away":
        post_letter(db, client, "schedule")
