"""Ouvrir, prolonger et fermer les sessions du site."""

from uuid import UUID

from fastapi import APIRouter, Request, Response

from tamis_api.access import COOKIE, Client, Member, Services, Shared
from tamis_api.database import Connection
from tamis_api.security import digest, new_secret

LASTING_DAYS = 90  # sans visite ; chaque visite repart pour 90 jours
MAX_DAYS = 365  # depuis la connexion : au-delà, il faut prouver à nouveau qui l'on est
OWNER_MARK = "tamis_proprietaire"  # dit au site de ne pas compter les visites de cet appareil
SHORT_HOURS = 12  # le propriétaire, ou un appareil où l'on ne reste pas connecté
router = APIRouter()


def open_session(db: Connection, client: UUID, lasting: bool) -> str:
    token = new_secret()
    db.execute("UPDATE clients SET last_used_at = now() WHERE id = %s", [client])
    db.execute("DELETE FROM sessions WHERE expires_at < now()")
    db.execute(
        "INSERT INTO sessions (token_hash, client_id, lasting, expires_at)"
        " VALUES (%s, %s, %s, now() + make_interval(hours => %s))",
        [digest(token), client, lasting, LASTING_DAYS * 24 if lasting else SHORT_HOURS],
    )
    return token


def give_cookie(response: Response, shared: Services, token: str, seconds: int | None) -> None:
    """Sans durée, le navigateur oublie le cookie en se fermant."""
    response.set_cookie(
        COOKIE, token, max_age=seconds, httponly=True,
        secure=shared.settings.online, samesite="strict",
    )  # fmt: skip


def welcome(response: Response, shared: Services, token: str, lasting: bool) -> None:
    give_cookie(response, shared, token, LASTING_DAYS * 86400 if lasting else None)


def mark_owner(response: Response, shared: Services) -> None:
    """Reste après la déconnexion : la session du propriétaire ne dure que 12 heures. Ne prouve
    rien et n'ouvre rien : qui la recopie n'obtient que de ne pas être compté."""
    response.set_cookie(
        OWNER_MARK, "1", max_age=MAX_DAYS * 86400, httponly=True,
        secure=shared.settings.online, samesite="strict",
    )  # fmt: skip


def extend(request: Request, response: Response, shared: Services, client: Client) -> None:
    """Au plus une écriture par jour et par session."""
    if client.owner:
        mark_owner(response, shared)
    token = request.cookies.get(COOKIE)
    if client.kind != "account" or not token:
        return
    with shared.database.system() as db:
        row = db.execute(
            "UPDATE sessions SET expires_at = least(now() + make_interval(days => %(days)s),"
            " created_at + make_interval(days => %(most)s)) WHERE token_hash = %(token)s"
            " AND lasting AND expires_at + interval '1 day' < least(now()"
            " + make_interval(days => %(days)s), created_at + make_interval(days => %(most)s))"
            " RETURNING extract(epoch FROM expires_at - now())::int AS seconds",
            {"days": LASTING_DAYS, "most": MAX_DAYS, "token": digest(token)},
        ).fetchone()
        if row:
            db.execute("UPDATE clients SET last_used_at = now() WHERE id = %s", [client.id])
    if row:
        give_cookie(response, shared, token, row["seconds"])


@router.delete("/sessions", status_code=204, include_in_schema=False)
def close_others(request: Request, member: Member, shared: Shared) -> None:
    """Ferme les autres appareils ; celui qui le demande reste connecté."""
    with shared.database.system() as db:
        db.execute(
            "DELETE FROM sessions WHERE client_id = %s AND token_hash <> %s",
            [member.id, digest(request.cookies.get(COOKIE, ""))],
        )
