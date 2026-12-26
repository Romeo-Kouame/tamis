"""Session, clés API et jetons de fichier."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Request, Response

from tamis_api.access import COOKIE, Anyone, Member, Owner, RelayOnly, Shared, address, limit
from tamis_api.errors import ApiError, invalid, not_found
from tamis_api.overview import count_event
from tamis_api.schemas import (
    CreatedKey,
    FileToken,
    FileTokenRequest,
    Key,
    KeyChange,
    KeyRequest,
    Login,
    Me,
    NewKey,
    ReceivedRequest,
)
from tamis_api.security import (
    FILE_PREFIX,
    KEY_PREFIX,
    digest,
    hash_address,
    new_secret,
    password_matches,
)
from tamis_api.sessions import extend

MAX_FAILURES = 5
MAX_REQUESTS = 100  # demandes en attente : au-delà, c'est un abus
router = APIRouter()

KEYS = (
    "SELECT c.id, c.name, c.key_prefix AS prefix, c.daily_quota, coalesce(u.jobs, 0) AS used_today,"
    " c.created_at, c.last_used_at, c.revoked_at FROM clients c LEFT JOIN usage_daily u"
    " ON u.client_id = c.id AND u.day = (now() AT TIME ZONE 'UTC')::date WHERE c.kind = 'key'"
)


@router.get("/me", tags=["Accès"], summary="Votre accès et votre consommation du jour")
def me(client: Anyone, request: Request, response: Response, shared: Shared) -> Me:
    extend(request, response, shared, client)
    with shared.database.client(client.id) as db:
        row = db.execute(
            "SELECT jobs FROM usage_daily WHERE client_id = %s"
            " AND day = (now() AT TIME ZONE 'UTC')::date",
            [client.id],
        ).fetchone()
    return Me(
        kind=client.kind,
        name=client.name,
        email=client.email,
        daily_quota=client.daily_quota,
        used_today=row["jobs"] if row else 0,
    )


# --- Session ---


@router.post(
    "/session", status_code=204, tags=["Propriétaire"], summary="Se connecter",
)  # fmt: skip
def log_in(login: Login, request: Request, response: Response, shared: Shared) -> None:
    settings = shared.settings
    place = hash_address(address(request, settings), settings.ip_hash_secret)
    # L'essai est compté avant la vérification : des essais simultanés ne passent pas au travers.
    with shared.database.system() as db:
        db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [place.hex()])
        failures = db.execute(
            "SELECT count(*) AS n FROM login_failures WHERE ip_hash = %s"
            " AND failed_at > now() - interval '15 minutes'",
            [place],
        ).fetchall()[0]["n"]
        if failures >= MAX_FAILURES:
            raise ApiError(
                429, "too_many_attempts", "Trop de tentatives. Réessayez plus tard.",
                {"Retry-After": "900"},
            )  # fmt: skip
        db.execute("INSERT INTO login_failures (ip_hash) VALUES (%s)", [place])
        owner = db.execute(
            "SELECT id, password_hash FROM clients WHERE kind = 'owner' AND email = %s",
            [login.email.strip().lower().replace("\0", "")],
        ).fetchone()
    stored = owner["password_hash"] if owner else None
    if not password_matches(stored, login.password) or owner is None:
        raise ApiError(401, "wrong_credentials", "Identifiants incorrects.")
    token = new_secret()
    with shared.database.system() as db:
        db.execute("DELETE FROM login_failures WHERE ip_hash = %s", [place])
        db.execute("DELETE FROM sessions WHERE expires_at < now()")
        # Le mot de passe a pu changer pendant la vérification : l'ancien n'ouvre plus rien.
        opened = db.execute(
            "INSERT INTO sessions (token_hash, client_id) SELECT %s, id FROM"
            " (SELECT id FROM clients WHERE id = %s AND password_hash = %s FOR SHARE) AS owner"
            " RETURNING client_id",
            [digest(token), owner["id"], stored],
        ).fetchone()
    if opened is None:
        raise ApiError(401, "wrong_credentials", "Identifiants incorrects.")
    response.set_cookie(
        COOKIE, token, max_age=12 * 3600, httponly=True, secure=settings.online, samesite="strict"
    )


@router.delete("/session", status_code=204, tags=["Propriétaire"], summary="Se déconnecter")
def log_out(request: Request, response: Response, shared: Shared, _: Member) -> None:
    with shared.database.system() as db:
        db.execute(
            "DELETE FROM sessions WHERE token_hash = %s", [digest(request.cookies.get(COOKIE, ""))]
        )
    response.delete_cookie(COOKIE, httponly=True, secure=shared.settings.online, samesite="strict")


# --- Clés ---


@router.post("/keys", status_code=201, tags=["Propriétaire"], summary="Créer une clé")
def create_key(new: NewKey, owner: Owner, shared: Shared) -> CreatedKey:
    key = new_secret(KEY_PREFIX)
    with shared.database.client(owner.id) as db:
        id_ = db.execute(
            "INSERT INTO clients (kind, name, daily_quota, key_prefix, key_hash)"
            " VALUES ('key', %s, %s, %s, %s) RETURNING id",
            [new.name, new.daily_quota, key[: len(KEY_PREFIX) + 4], digest(key)],
        ).fetchall()[0]["id"]
        row = _key(db.execute(KEYS + " AND c.id = %s", [id_]).fetchone())
    return CreatedKey(**row, key=key)


@router.get("/keys", tags=["Propriétaire"], summary="Lister les clés")
def list_keys(owner: Owner, shared: Shared) -> list[Key]:
    with shared.database.client(owner.id) as db:
        rows = db.execute(KEYS + " ORDER BY c.created_at DESC, c.id LIMIT 200").fetchall()
    return [Key(**row) for row in rows]


@router.patch("/keys/{key_id}", tags=["Propriétaire"], summary="Renommer ou changer le quota")
def change_key(key_id: UUID, change: KeyChange, owner: Owner, shared: Shared) -> Key:
    with shared.database.client(owner.id) as db:
        db.execute(
            "UPDATE clients SET name = coalesce(%s, name), daily_quota = coalesce(%s, daily_quota)"
            " WHERE id = %s AND kind = 'key'",
            [change.name, change.daily_quota, key_id],
        )
        return Key(**_key(db.execute(KEYS + " AND c.id = %s", [key_id]).fetchone()))


@router.delete("/keys/{key_id}", tags=["Propriétaire"], summary="Révoquer une clé")
def revoke_key(key_id: UUID, owner: Owner, shared: Shared) -> Key:
    """Effet immédiat et définitif. Les analyses de cette clé expirent normalement."""
    with shared.database.client(owner.id) as db:
        db.execute(
            "UPDATE clients SET revoked_at = coalesce(revoked_at, now())"
            " WHERE id = %s AND kind = 'key'",
            [key_id],
        )
        return Key(**_key(db.execute(KEYS + " AND c.id = %s", [key_id]).fetchone()))


def _key(row: dict[str, Any] | None) -> dict[str, Any]:
    if row is None:
        raise not_found()
    return row


# --- Demandes de clé ---


@router.post(
    "/key-requests", status_code=202, include_in_schema=False, dependencies=[RelayOnly]
)  # fmt: skip
def request_key(asked: KeyRequest, request: Request, shared: Shared) -> None:
    """Même réponse si l'e-mail a déjà demandé : elle ne dit à personne qui est inscrit."""
    limit(shared.key_requests, address(request, shared.settings))
    if asked.website:
        return
    with shared.database.system() as db:
        waiting = db.execute("SELECT count(*) AS n FROM key_requests").fetchall()[0]["n"]
        if waiting >= MAX_REQUESTS:
            message = "Trop de demandes en attente. Écrivez à l'auteur par e-mail."
            raise ApiError(429, "too_many_requests", message, {"Retry-After": "86400"})
        new = db.execute(
            "INSERT INTO key_requests (name, email, reason) VALUES (%s, %s, %s)"
            " ON CONFLICT DO NOTHING",
            [asked.name, asked.email.lower(), asked.reason],
        ).rowcount
        if new:
            count_event(db, "request")


@router.get("/key-requests", tags=["Propriétaire"], summary="Lister les demandes de clé")
def list_requests(owner: Owner, shared: Shared) -> list[ReceivedRequest]:
    with shared.database.client(owner.id) as db:
        rows = db.execute(
            "SELECT id, name, email, reason, created_at FROM key_requests ORDER BY created_at"
        ).fetchall()
    return [ReceivedRequest(**row) for row in rows]


@router.delete(
    "/key-requests/{request_id}", status_code=204, tags=["Propriétaire"],
    summary="Effacer une demande de clé",
)  # fmt: skip
def delete_request(request_id: UUID, owner: Owner, shared: Shared) -> None:
    with shared.database.client(owner.id) as db:
        if not db.execute("DELETE FROM key_requests WHERE id = %s", [request_id]).rowcount:
            raise not_found()


# --- Jetons de fichier ---


@router.post(
    "/file-tokens", status_code=201, tags=["Propriétaire"], summary="Obtenir un jeton de fichier"
)
def create_file_token(asked: FileTokenRequest, member: Member, shared: Shared) -> FileToken:
    """Un envoi ou un téléchargement, sans passer par le site. Valable 5 minutes, une seule fois."""
    if (asked.job_id is None) != (asked.type is None):
        raise invalid("type", "Indiquez job_id et type ensemble, ou aucun des deux.")
    if asked.job_id is not None:
        with shared.database.client(member.id) as db:
            if not db.execute("SELECT 1 FROM jobs WHERE id = %s", [asked.job_id]).fetchone():
                raise not_found()
    token = new_secret(FILE_PREFIX)
    with shared.database.system() as db:
        db.execute("DELETE FROM file_tokens WHERE expires_at < now()")
        expires = db.execute(
            "INSERT INTO file_tokens (token_hash, client_id, job_id, file_type)"
            " VALUES (%s, %s, %s, %s) RETURNING expires_at",
            [digest(token), member.id, asked.job_id, asked.type],
        ).fetchall()[0]["expires_at"]
    return FileToken(token=token, expires_at=expires)
