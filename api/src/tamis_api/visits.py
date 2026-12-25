"""Compteur de visites de l'accueil : une par personne et par jour, sans cookie."""

from datetime import date

from fastapi import APIRouter, Request
from pydantic import BaseModel

from tamis_api.access import RelayOnly, Shared, address
from tamis_api.security import hash_address

router = APIRouter(prefix="/visits", include_in_schema=False, dependencies=[RelayOnly])


class Visits(BaseModel):
    total: int
    since: date | None


@router.post("", status_code=204)
def count_visit(request: Request, shared: Shared) -> None:
    settings = shared.settings
    with shared.database.system() as db:
        today = db.execute("SELECT (now() AT TIME ZONE 'UTC')::date AS day").fetchall()[0]["day"]
        # Le jour entre dans l'empreinte : deux visites de jours différents ne se rapprochent pas.
        visitor = hash_address(f"{today} {address(request, settings)}", settings.ip_hash_secret)
        new = db.execute(
            "INSERT INTO visitors (day, visitor) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            [today, visitor],
        ).rowcount
        if new:
            db.execute(
                "INSERT INTO visits_daily AS v (day) VALUES (%s)"
                " ON CONFLICT (day) DO UPDATE SET visits = v.visits + 1",
                [today],
            )


@router.get("")
def read_visits(shared: Shared) -> Visits:
    with shared.database.system() as db:
        row = db.execute(
            "SELECT coalesce(sum(visits), 0)::int AS total, min(day) AS since FROM visits_daily"
        ).fetchall()[0]
    return Visits(**row)
