"""Comptes : entrée par code ou par Google, suppression, et suivi par le propriétaire."""

import hmac
import secrets
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Request, Response

from tamis_api.access import (
    COOKIE,
    Member,
    Owner,
    RelayOnly,
    Services,
    Shared,
    address,
    limit,
    shared_limit,
)
from tamis_api.database import Connection
from tamis_api.errors import ApiError, not_found
from tamis_api.overview import count_event
from tamis_api.schemas import (
    Account,
    Accounts,
    Block,
    CodeAnswer,
    CodeRequest,
    GoogleAnswer,
    IssuedCode,
)
from tamis_api.sessions import open_session, welcome

CODES_PER_HOUR = 5  # par adresse e-mail : personne ne peut remplir la boîte d'un autre
CODES_PER_DAY = 200  # en tout : la boîte qui envoie a sa propre limite
TRIES = 5
MAX_ACCOUNTS = 500
router = APIRouter()


def _hash(shared: Services, email: str, code: str) -> bytes:
    """Six chiffres se devinent : l'empreinte dépend d'un secret absent de la base."""
    return hmac.digest(
        shared.settings.ip_hash_secret.encode(), f"code:{email}:{code}".encode(), "sha256"
    )


@router.post("/codes", status_code=201, include_in_schema=False, dependencies=[RelayOnly])
def issue_code(asked: CodeRequest, request: Request, shared: Shared) -> IssuedCode:
    """Le code est rendu au serveur du site, qui l'envoie par e-mail. Il ne va pas au navigateur."""
    limit(shared.codes, address(request, shared.settings))
    email, code = asked.email.lower(), f"{secrets.randbelow(1_000_000):06}"
    with shared.database.system() as db:
        _lock(db, "codes")
        sent = db.execute(
            "SELECT count(*) AS day, count(*) FILTER (WHERE email = %s"
            " AND created_at > now() - interval '1 hour') AS hour"
            " FROM login_codes WHERE created_at > now() - interval '1 day'",
            [email],
        ).fetchall()[0]
        if sent["hour"] >= CODES_PER_HOUR or sent["day"] >= CODES_PER_DAY:
            message = "Trop de codes demandés. Réessayez plus tard."
            raise ApiError(429, "too_many_requests", message, {"Retry-After": "3600"})
        # Le propriétaire entre par son mot de passe : une ligne sans code possible est comptée,
        # pour que son adresse réponde comme les autres, limite comprise.
        owner = db.execute(
            "SELECT 1 FROM clients WHERE kind = 'owner' AND email = %s", [email]
        ).fetchone()
        db.execute(
            "INSERT INTO login_codes (email, code_hash) VALUES (%s, %s)",
            [email, secrets.token_bytes(32) if owner else _hash(shared, email, code)],
        )
    return IssuedCode(email=email, code=None if owner else code)


@router.post("/codes/check", status_code=204, include_in_schema=False, dependencies=[RelayOnly])
def check_code(given: CodeAnswer, request: Request, response: Response, shared: Shared) -> None:
    """Ouvre la session. À la première connexion, crée le compte, si les règles sont acceptées."""
    limit(shared.code_checks, address(request, shared.settings))
    email, token = given.email.lower(), ""
    with shared.database.system() as db:
        # L'essai est compté avant la comparaison : des essais simultanés ne passent pas au travers.
        row = db.execute(
            "UPDATE login_codes SET tries = tries + 1 WHERE id ="
            " (SELECT id FROM login_codes WHERE email = %s ORDER BY id DESC LIMIT 1)"
            " AND NOT used AND tries < %s AND created_at > now() - interval '10 minutes'"
            " RETURNING id, code_hash",
            [email, TRIES],
        ).fetchone()
    if row is None or not hmac.compare_digest(row["code_hash"], _hash(shared, email, given.code)):
        raise wrong_code()
    with shared.database.system() as db:
        _lock(db, "comptes")
        account = _find(db, email)
        if account is None and not given.consent:
            # Le code reste bon : la même personne le renvoie avec son accord.
            db.execute("UPDATE login_codes SET tries = tries - 1 WHERE id = %s", [row["id"]])
        elif not db.execute(
            "UPDATE login_codes SET used = true WHERE id = %s AND NOT used", [row["id"]]
        ).rowcount:
            raise wrong_code()
        else:
            account = account or _create(shared, db, email)
            if account["revoked_at"] is None:
                token = open_session(db, account["id"], given.remember)
    _check_open(account)
    welcome(response, shared, token, given.remember)


@router.post("/google", status_code=204, include_in_schema=False, dependencies=[RelayOnly])
def enter_with_google(
    given: GoogleAnswer, request: Request, response: Response, shared: Shared
) -> None:
    """Le serveur du site a vérifié l'adresse auprès de Google. Le navigateur n'y a pas accès.

    Même adresse, même compte : qui entrait par code retrouve ses analyses.
    """
    limit(shared.code_checks, address(request, shared.settings))
    email, token = given.email.lower(), ""
    with shared.database.system() as db:
        _lock(db, "comptes")
        if db.execute(
            "SELECT 1 FROM clients WHERE kind = 'owner' AND email = %s", [email]
        ).fetchone():
            message = "Cette adresse entre avec son mot de passe."
            raise ApiError(403, "password_only", message)
        account = _find(db, email)
        if account is None and given.consent:
            account = _create(shared, db, email)
        if account and account["revoked_at"] is None:
            token = open_session(db, account["id"], given.remember)
    _check_open(account)
    welcome(response, shared, token, given.remember)


def _find(db: Connection, email: str) -> dict[str, Any] | None:
    return db.execute(
        "SELECT id, revoked_at FROM clients WHERE kind = 'account' AND email = %s", [email]
    ).fetchone()


def _check_open(account: dict[str, Any] | None) -> None:
    if account is None:
        raise ApiError(409, "consent_needed", "Votre adresse est vérifiée. Acceptez les règles.")
    if account["revoked_at"] is not None:
        message = "Ce compte est bloqué. Écrivez à l'auteur depuis la page Contact."
        raise ApiError(403, "blocked", message)


def wrong_code() -> ApiError:
    message = "Code faux ou expiré. Vérifiez-le, ou demandez-en un autre."
    return ApiError(400, "wrong_code", message)


def _lock(db: Connection, name: str) -> None:
    """Un à la fois, jusqu'à la fin de la transaction : les totaux sont comptés exactement."""
    db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [name])


def _create(shared: Services, db: Connection, email: str) -> dict[str, Any]:
    count = db.execute("SELECT count(*) AS n FROM clients WHERE kind = 'account'").fetchall()
    if count[0]["n"] >= MAX_ACCOUNTS:
        message = "Les inscriptions sont complètes pour le moment."
        raise ApiError(429, "accounts_full", message, {"Retry-After": "86400"})
    count_event(db, "account")
    return db.execute(
        "INSERT INTO clients (kind, name, email, daily_quota) VALUES ('account', %s, %s, %s)"
        " RETURNING id, revoked_at",
        [email.split("@")[0][:60], email, shared.settings.account_daily_jobs],
    ).fetchall()[0]


# --- Suppression ---


@router.delete("/me", status_code=204, tags=["Accès"], include_in_schema=False)
def delete_me(client: Member, response: Response, shared: Shared) -> None:
    if client.kind != "account":
        raise ApiError(403, "accounts_only", "Ce compte ne se supprime pas ici.")
    remove(shared, client.id)
    response.delete_cookie(COOKIE, httponly=True, secure=shared.settings.online, samesite="strict")


def remove(shared: Services, account: UUID) -> None:
    """Le compte, ses analyses et leurs fichiers. Une panne en route se répare en recommençant."""
    with shared.database.system() as db:
        # Un jeton déjà donné ne sert plus. La session reste jusqu'au bout.
        db.execute("DELETE FROM file_tokens WHERE client_id = %s", [account])
        found = db.execute("SELECT id FROM jobs WHERE client_id = %s", [account]).fetchall()
    for job in (row["id"] for row in found):
        shared.dispatcher.cancel(job)
        shared.storage.delete(job)
    with shared.database.system() as db:
        db.execute("DELETE FROM jobs WHERE client_id = %s", [account])
        db.execute("DELETE FROM clients WHERE id = %s AND kind = 'account'", [account])
        # Les codes envoyés restent un jour : sinon, supprimer son compte lèverait leur limite.
    shared.dispatcher.wake()


# --- Suivi par le propriétaire ---


@router.get("/accounts", tags=["Propriétaire"], summary="Lister les comptes")
def list_accounts(owner: Owner, shared: Shared) -> Accounts:
    """Adresses et nombres seulement : le propriétaire ne voit pas les analyses des autres."""
    with shared.database.client(owner.id) as db:
        rows = db.execute(
            "SELECT c.id, c.email, c.daily_quota, coalesce(u.jobs, 0) AS used_today, c.created_at,"
            " c.last_used_at, c.revoked_at IS NOT NULL AS blocked FROM clients c"
            " LEFT JOIN usage_daily u ON u.client_id = c.id"
            " AND u.day = (now() AT TIME ZONE 'UTC')::date"
            " WHERE c.kind = 'account' ORDER BY c.created_at DESC, c.id LIMIT %s",
            [MAX_ACCOUNTS],
        ).fetchall()
    with shared.database.system() as db:
        day = db.execute(
            "SELECT jobs FROM accounts_daily WHERE day = (now() AT TIME ZONE 'UTC')::date"
        ).fetchone()
        limit_ = shared_limit(db, shared.settings)
    return Accounts(
        used_today=day["jobs"] if day else 0,
        daily_limit=limit_,
        accounts=[Account(**row) for row in rows],
    )


@router.post(
    "/accounts/{account_id}/block", status_code=204, tags=["Propriétaire"],
    summary="Bloquer ou débloquer un compte",
)  # fmt: skip
def block_account(account_id: UUID, asked: Block, owner: Owner, shared: Shared) -> None:
    with shared.database.client(owner.id) as db:
        changed = db.execute(
            "UPDATE clients SET revoked_at = CASE WHEN %s THEN now() END"
            " WHERE id = %s AND kind = 'account'",
            [asked.blocked, account_id],
        )
        if not changed.rowcount:
            raise not_found()
    if asked.blocked:
        with shared.database.system() as db:
            db.execute("DELETE FROM sessions WHERE client_id = %s", [account_id])


@router.delete(
    "/accounts/{account_id}", status_code=204, tags=["Propriétaire"],
    summary="Supprimer un compte et ses analyses",
)  # fmt: skip
def delete_account(account_id: UUID, owner: Owner, shared: Shared) -> None:
    with shared.database.client(owner.id) as db:
        if not db.execute(
            "SELECT 1 FROM clients WHERE id = %s AND kind = 'account'", [account_id]
        ).fetchone():
            raise not_found()
    remove(shared, account_id)
