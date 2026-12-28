"""Tableau de bord du propriétaire : des totaux, jamais une personne ni un fichier."""

from datetime import timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query

from tamis_api.access import Owner, RelayOnly, Shared
from tamis_api.database import Connection
from tamis_api.errors import ApiError, invalid, not_found
from tamis_api.schemas import (
    AiQuota,
    Announcement,
    Figure,
    Funnel,
    Health,
    NewAnnouncement,
    Overview,
    OverviewDay,
    OwnerCard,
    ToDo,
    VisitSource,
)

MAX_ANNOUNCEMENTS = 20
router = APIRouter()

# Un jour par ligne, sur la période demandée et la précédente. « guests » : tous sauf le
# propriétaire, dont les essais gonfleraient les chiffres.
DAILY = """
WITH days AS (
  SELECT generate_series(%(start)s::date, %(today)s::date, interval '1 day')::date AS day
)
SELECT d.day,
  coalesce((SELECT visits FROM visits_daily v WHERE v.day = d.day), 0) AS visits,
  coalesce((SELECT sum(u.jobs) FROM usage_daily u JOIN clients c ON c.id = u.client_id
            WHERE u.day = d.day AND c.kind = 'key'), 0)::int
    + coalesce((SELECT jobs FROM accounts_daily a WHERE a.day = d.day), 0) AS jobs,
  coalesce((SELECT sum(u.jobs) FROM usage_daily u JOIN clients c ON c.id = u.client_id
            WHERE u.day = d.day AND c.kind = 'owner'), 0)::int AS own_jobs,
  (SELECT count(*) FROM clients c WHERE c.kind = 'key'
     AND (c.created_at AT TIME ZONE 'UTC')::date = d.day)::int AS keys,
  coalesce((SELECT count FROM events_daily e WHERE e.day = d.day AND kind = 'account'), 0)
    AS accounts,
  coalesce((SELECT count FROM events_daily e WHERE e.day = d.day AND kind = 'request'), 0)
    AS requests
FROM days d ORDER BY d.day
"""
HEALTH = """
SELECT count(*) FILTER (WHERE status = 'completed')::int AS completed,
  count(*) FILTER (WHERE status = 'failed')::int AS failed,
  count(*) FILTER (WHERE status = 'awaiting_review')::int AS waiting,
  percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM finished_at - started_at))
    FILTER (WHERE status = 'completed' AND reruns = 0) AS seconds
FROM jobs WHERE (created_at AT TIME ZONE 'UTC')::date >= %s
"""


def count_event(db: Connection, kind: Literal["request", "account"]) -> None:
    db.execute(
        "INSERT INTO events_daily AS e (kind) VALUES (%s)"
        " ON CONFLICT (day, kind) DO UPDATE SET count = e.count + 1",
        [kind],
    )


@router.get("/overview", tags=["Propriétaire"], summary="Tableau de bord")
def overview(
    owner: Owner,
    shared: Shared,
    days: Annotated[int, Query(description="7, 30 ou 90.")] = 30,
) -> Overview:
    if days not in (7, 30, 90):
        raise invalid("days", "Valeurs acceptées : 7, 30 ou 90.")
    with shared.database.system() as db:
        # Le jour de PostgreSQL, comme tous les compteurs.
        now = db.execute(
            "SELECT (now() AT TIME ZONE 'UTC')::date AS today,"
            " least((SELECT min(day) FROM visits_daily),"
            "  (SELECT min(created_at AT TIME ZONE 'UTC')::date FROM clients)) AS since"
        ).fetchall()[0]
        today, since = now["today"], now["since"] or now["today"]
        first = today - timedelta(days=days - 1)
        rows = db.execute(DAILY, {"start": first - timedelta(days=days), "today": today}).fetchall()
        before, current = rows[:days], rows[days:]
        users = db.execute(
            "SELECT count(DISTINCT u.client_id)::int AS n FROM usage_daily u"
            " JOIN clients c ON c.id = u.client_id WHERE c.kind <> 'owner' AND u.day >= %s",
            [first],
        ).fetchall()[0]["n"]
        waiting = db.execute(
            "SELECT (SELECT count(*) FROM key_requests)::int AS key_requests,"
            " (SELECT count(*) FROM messages)::int AS messages,"
            " (SELECT count(*) FROM browser_errors)::int AS errors,"
            " (SELECT count(*) FROM open_questions)::int AS questions"
        ).fetchall()[0]
        sources = db.execute(
            "SELECT source, sum(visits)::int AS visits FROM visits_sources WHERE day >= %s"
            " GROUP BY source ORDER BY 2 DESC, 1",
            [first],
        ).fetchall()
        sources_since = db.execute("SELECT min(day) AS day FROM visits_sources").fetchall()[0]
        health = db.execute(HEALTH, [first]).fetchall()[0]
        card = db.execute(
            "SELECT created_at, (SELECT max(s.created_at) FROM sessions s"
            "  WHERE s.client_id = c.id AND s.expires_at > now()) AS connected_at"
            " FROM clients c WHERE c.id = %s",
            [owner.id],
        ).fetchall()[0]
        used = db.execute(
            "SELECT coalesce(sum(calls), 0)::int AS calls, coalesce(sum(tokens), 0)::int AS tokens"
            " FROM llm_usage_daily WHERE day = %s",
            [today],
        ).fetchall()[0]

    def total(rows: list[dict[str, Any]], *names: str) -> int:
        return sum(row[name] for row in rows for name in names)

    # Sans période précédente complète, une comparaison mentirait. Les compteurs d'utilisation
    # sont effacés après 90 jours : la période de 90 jours n'a donc jamais de comparaison.
    whole = since <= before[0]["day"] and days < 90

    def figure(name: str) -> Figure:
        return Figure(now=total(current, name), before=total(before, name) if whole else None)

    settings = shared.settings
    return Overview(
        days=days,
        since=since,
        visits=figure("visits"),
        jobs=figure("jobs"),
        keys=figure("keys"),
        accounts=figure("accounts"),
        own_jobs=total(current, "own_jobs"),
        daily=[OverviewDay(**row) for row in current],
        previous=[OverviewDay(**row) for row in before] if whole else [],
        todo=ToDo(**waiting),
        funnel=Funnel(
            visits=total(current, "visits"),
            asked=total(current, "requests", "accounts"),
            granted=total(current, "keys", "accounts"),
            active=users,
        ),
        sources=[VisitSource(**row) for row in sources],
        sources_since=sources_since["day"],
        health=Health(**health),
        ai=AiQuota(
            calls=used["calls"], max_calls=settings.ai_daily_calls,
            tokens=used["tokens"], max_tokens=settings.ai_daily_tokens,
        ) if settings.ai_provider else None,
        owner=OwnerCard(**card),
    )  # fmt: skip


# --- Annonces ---


@router.get("/announcements/current", include_in_schema=False, dependencies=[RelayOnly])
def current_announcement(shared: Shared) -> Announcement | None:
    """La plus récente de celles en cours : une seule à la fois."""
    with shared.database.system() as db:
        row = db.execute(
            "SELECT id, text, link, starts_at, ends_at FROM announcements"
            " WHERE starts_at <= now() AND ends_at > now() ORDER BY starts_at DESC, id LIMIT 1"
        ).fetchone()
    return Announcement(**row) if row else None


@router.get("/announcements", tags=["Propriétaire"], summary="Lister les annonces")
def list_announcements(owner: Owner, shared: Shared) -> list[Announcement]:
    with shared.database.client(owner.id) as db:
        rows = db.execute(
            "SELECT id, text, link, starts_at, ends_at FROM announcements"
            " WHERE ends_at > now() ORDER BY starts_at"
        ).fetchall()
    return [Announcement(**row) for row in rows]


@router.post(
    "/announcements", status_code=201, tags=["Propriétaire"], summary="Afficher une annonce"
)
def announce(sent: NewAnnouncement, owner: Owner, shared: Shared) -> Announcement:
    with shared.database.client(owner.id) as db:
        now = db.execute("SELECT now() AS now").fetchall()[0]["now"]
        starts = max(sent.starts_at or now, now)
        if not timedelta(0) < sent.ends_at - starts <= timedelta(days=90):
            raise invalid("ends_at", "La fin vient après le début, 90 jours plus tard au plus.")
        count = db.execute("SELECT count(*) AS n FROM announcements WHERE ends_at > now()")
        if count.fetchall()[0]["n"] >= MAX_ANNOUNCEMENTS:
            raise ApiError(409, "too_many", "Retirez une annonce avant d'en ajouter une autre.")
        row = db.execute(
            "INSERT INTO announcements (text, link, starts_at, ends_at) VALUES (%s, %s, %s, %s)"
            " RETURNING id, text, link, starts_at, ends_at",
            [sent.text, sent.link, starts, sent.ends_at],
        ).fetchall()[0]
    return Announcement(**row)


@router.delete(
    "/announcements/{announcement_id}", status_code=204, tags=["Propriétaire"],
    summary="Retirer une annonce",
)  # fmt: skip
def withdraw(announcement_id: UUID, owner: Owner, shared: Shared) -> None:
    with shared.database.client(owner.id) as db:
        if not db.execute("DELETE FROM announcements WHERE id = %s", [announcement_id]).rowcount:
            raise not_found()
