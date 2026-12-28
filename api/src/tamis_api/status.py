"""État du service : les contrôles faits depuis GitHub, deux fois par jour, sur trente jours.

Un contrôle raté ne peut pas être écrit pendant la panne : GitHub le garde et le renvoie au
contrôle suivant.
"""

from fastapi import APIRouter

from tamis_api.access import MaintenanceOnly, RelayOnly, Shared
from tamis_api.schemas import Checks, ServiceState, StatusDay

DAYS = 30
router = APIRouter(include_in_schema=False)


@router.post("/maintenance/checks", status_code=204, dependencies=[MaintenanceOnly])
def record(sent: Checks, shared: Shared) -> None:
    with shared.database.system() as db:
        db.cursor().executemany(
            "INSERT INTO status_checks (at, site, api, base) VALUES (%s, %s, %s, %s)"
            " ON CONFLICT DO NOTHING",
            [(check.at, check.site, check.api, check.base) for check in sent.checks],
        )


@router.get("/status", dependencies=[RelayOnly])
def state(shared: Shared) -> ServiceState:
    """Rien que des nombres : ni adresse de serveur, ni cause d'une panne."""
    with shared.database.system() as db:
        rows = db.execute(
            "SELECT (at AT TIME ZONE 'UTC')::date AS day, count(*) AS checks,"
            " count(*) FILTER (WHERE site) AS site, count(*) FILTER (WHERE api) AS api,"
            " count(*) FILTER (WHERE base) AS base, max(at) AS last FROM status_checks"
            " WHERE at > now() - make_interval(days => %s) GROUP BY 1 ORDER BY 1",
            [DAYS],
        ).fetchall()
    last = max((row.pop("last") for row in rows), default=None)
    return ServiceState(
        ai=shared.helper is not None, last=last, days=[StatusDay(**row) for row in rows]
    )
