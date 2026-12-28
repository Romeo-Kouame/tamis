"""Objectifs chiffrés : ce que le client vise pour une colonne, d'un fichier à l'autre.

Le site compare lui-même l'objectif au tableau de bord. Ici, on garde seulement le nom de la colonne
et le chiffre visé : aucune valeur du fichier.
"""

from typing import Any
from uuid import UUID

from fastapi import APIRouter

from tamis_api.access import Anyone, Shared
from tamis_api.errors import ApiError, not_found
from tamis_api.schemas import Goal, NewGoal

MAX_GOALS = 20  # par client
router = APIRouter(tags=["Analyses"])


def _shown(row: dict[str, Any]) -> Goal:
    return Goal.model_validate({**row, "value": row["value"] or None})


@router.get("/goals", summary="Vos objectifs")
def list_goals(client: Anyone, shared: Shared) -> list[Goal]:
    with shared.database.client(client.id) as db:
        # Un objectif consulté sert encore : il est gardé un an de plus.
        db.execute(
            "UPDATE goals SET updated_at = now() WHERE updated_at < now() - interval '1 day'"
        )
        rows = db.execute("SELECT * FROM goals ORDER BY created_at, id").fetchall()
    return [_shown(row) for row in rows]


@router.post("/goals", status_code=201, summary="Fixer un objectif")
def set_goal(asked: NewGoal, client: Anyone, shared: Shared) -> Goal:
    """Un seul objectif par colonne et par durée : le nouveau remplace l'ancien."""
    with shared.database.client(client.id) as db:
        # Un seul ajout à la fois par client : sinon, deux envois simultanés dépassent la limite.
        db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 11))", [str(client.id)])
        row = db.execute(
            "INSERT INTO goals (client_id, measure, value, per, direction, target)"
            " VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (client_id, measure, value, per)"
            " DO UPDATE SET direction = EXCLUDED.direction, target = EXCLUDED.target,"
            " updated_at = now() RETURNING *",
            [client.id, asked.measure, asked.value or "", asked.per, asked.direction, asked.target],
        ).fetchall()[0]
        count = db.execute("SELECT count(*) AS n FROM goals").fetchall()[0]["n"]
        if count > MAX_GOALS:  # l'erreur annule l'ajout
            raise ApiError(409, "too_many", f"{MAX_GOALS} objectifs au plus : retirez-en un.")
    return _shown(row)


@router.delete("/goals/{goal_id}", status_code=204, summary="Retirer un objectif")
def delete_goal(goal_id: UUID, client: Anyone, shared: Shared) -> None:
    with shared.database.client(client.id) as db:
        if not db.execute("DELETE FROM goals WHERE id = %s", [goal_id]).rowcount:
            raise not_found()
