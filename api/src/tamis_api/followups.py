"""Suivi des décisions : ce que le client a décidé, et ce que disent ses fichiers suivants.

Tout le calcul est dans tamis_engine.followup. Ici, on garde sa note, le point de départ et les
mesures déjà faites, car les fichiers eux-mêmes disparaissent après quelques jours.
"""

import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter
from tamis_engine.followup import baseline, check, expected

from tamis_api.access import Anyone, Shared
from tamis_api.errors import ApiError, not_found
from tamis_api.jobs import completed
from tamis_api.schemas import Checked, Followup, NewFollowup
from tamis_api.storage import read

MAX_FOLLOWUPS = 30  # par client
MAX_CHECKS = 24  # par décision : deux ans, à un fichier par mois
router = APIRouter(tags=["Analyses"])


def _shown(row: dict[str, Any]) -> Followup:
    return Followup(**row, **{key: row["target"][key] for key in ("dimension", "segment", "text")})


@router.post("/followups", status_code=201, summary="Suivre une décision")
def follow(asked: NewFollowup, client: Anyone, shared: Shared) -> Followup:
    """Garde un an le nom du groupe visé, sa moyenne et celle du reste. Aucune ligne du fichier."""
    row = completed(shared, client, asked.job_id)
    result = json.loads(read(shared.storage, asked.job_id, "result.json"))
    decision = next((d for d in result["decisions"] if d["id"] == asked.decision), None)
    if decision is None:
        raise not_found()
    if "follow" not in decision:
        raise ApiError(
            409, "too_old", "Cette analyse date d'avant le suivi : relancez-la, puis réessayez."
        )
    tracks = json.loads(read(shared.storage, asked.job_id, "tracks.json"))
    target = baseline(tracks, decision["filter"])
    if target is None:
        raise ApiError(
            422, "not_followable", "Cette décision ne vise pas un groupe précis : rien à mesurer."
        )
    today = datetime.now(UTC).date()
    with shared.database.client(client.id) as db:
        # Un seul ajout à la fois par client : sinon, deux envois simultanés dépassent la limite.
        db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 8))", [str(client.id)])
        known = db.execute("SELECT job_id, decision FROM followups").fetchall()
        if {"job_id": asked.job_id, "decision": asked.decision} in known:
            raise ApiError(409, "already_followed", "Vous suivez déjà cette décision.")
        if len(known) >= MAX_FOLLOWUPS:
            raise ApiError(
                409, "too_many", f"{MAX_FOLLOWUPS} décisions suivies au plus : arrêtez-en une."
            )
        added = db.execute(
            "INSERT INTO followups (client_id, job_id, decision, title, note, since, direction,"
            " target) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING *",
            [
                client.id, row["id"], asked.decision, decision["title"], asked.note,
                asked.since or today, asked.direction or expected(target), json.dumps(target),
            ],
        ).fetchall()  # fmt: skip
    return _shown(added[0])


@router.get("/followups", summary="Vos décisions suivies")
def list_followups(client: Anyone, shared: Shared) -> list[Followup]:
    """De la plus récente à la plus ancienne, avec les mesures déjà faites."""
    with shared.database.client(client.id) as db:
        rows = db.execute("SELECT * FROM followups ORDER BY created_at DESC, id").fetchall()
    return [_shown(row) for row in rows]


@router.delete("/followups/{followup_id}", status_code=204, summary="Arrêter un suivi")
def unfollow(followup_id: UUID, client: Anyone, shared: Shared) -> None:
    """Efface la note, le point de départ et toutes les mesures."""
    with shared.database.client(client.id) as db:
        if not db.execute("DELETE FROM followups WHERE id = %s", [followup_id]).rowcount:
            raise not_found()


@router.post("/jobs/{job_id}/followups", summary="Mesurer vos décisions avec cette analyse")
def measure(job_id: UUID, client: Anyone, shared: Shared) -> list[Followup]:
    """Seules les décisions dont ce fichier parle. La mesure du jour est la dernière de `checks` ;
    à l'état `early`, elle est montrée sans être gardée."""
    job = completed(shared, client, job_id)
    result = json.loads(read(shared.storage, job_id, "result.json"))
    if not all("follow" in d for d in result["decisions"]):
        return []  # analyse d'avant le suivi : elle n'a pas de quoi mesurer
    found = []
    with shared.database.client(client.id) as db:
        rows = db.execute(
            "SELECT * FROM followups WHERE job_id <> %s ORDER BY created_at DESC, id FOR UPDATE",
            [job_id],
        ).fetchall()
        tracks = json.loads(read(shared.storage, job_id, "tracks.json")) if rows else None
        for row in rows:
            # Sans date dans le fichier, seule la date d'envoi dit qu'il vient après.
            if tracks is None or (tracks["end"] is None and job["created_at"] < row["created_at"]):
                continue
            told = check(row["target"], row["direction"], row["since"], tracks)
            if told is None:
                continue
            new = Checked(job_id=job_id, at=datetime.now(UTC), **told).model_dump(mode="json")
            # Le même mois renvoyé deux fois ne compte qu'une fois : la dernière mesure gagne.
            others = [
                old for old in row["checks"]
                if old["job_id"] != str(job_id)
                and (new["end"] is None or (old["start"], old["end"]) != (new["start"], new["end"]))
            ]  # fmt: skip
            if told["state"] != "early":
                kept = sorted([*others, new], key=lambda c: c["end"] or c["at"])[-MAX_CHECKS:]
                db.execute(
                    "UPDATE followups SET checks = %s, updated_at = now() WHERE id = %s",
                    [json.dumps(kept), row["id"]],
                )
            found.append(_shown({**row, "checks": [*others, new]}))
    return found
