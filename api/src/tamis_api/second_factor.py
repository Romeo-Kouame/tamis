"""Double vérification du propriétaire : un code à six chiffres de son téléphone (TOTP, RFC 6238).

Il l'active et l'arrête lui-même. Téléphone perdu : un code de secours, puis, en dernier recours,
la commande `tamis-admin sans-double-verification`, qui demande l'accès de migration.
"""

import base64
import hmac
import secrets
import time
from typing import Any
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Request, Response

from tamis_api.access import COOKIE, Client, Owner, RelayOnly, Services, Shared, address, limit
from tamis_api.database import Connection
from tamis_api.errors import ApiError
from tamis_api.schemas import (
    FactorCode,
    FactorSecret,
    FactorState,
    PasswordOnly,
    SecondStep,
    SpareCodes,
    StopFactor,
)
from tamis_api.security import digest, hash_address, new_secret, open_sealed, password_matches, seal
from tamis_api.sessions import SHORT_HOURS, give_cookie, open_session

PERIOD = 30
SPARES = 8
MAX_WRONG = 8  # codes faux en 15 minutes ; il faut déjà connaître le mot de passe pour essayer
router = APIRouter(include_in_schema=False, dependencies=[RelayOnly])


def code_at(secret: bytes, step: int) -> str:
    # SHA-1 : le seul choix que toutes les applications de codes acceptent.
    mark = hmac.digest(secret, step.to_bytes(8, "big"), "sha1")
    start = mark[-1] & 15
    number = int.from_bytes(mark[start : start + 4], "big") & 0x7FFF_FFFF
    return f"{number % 1_000_000:06}"


def _step_of(secret: bytes, code: str, after: int) -> int | None:
    """L'intervalle du code, à une demi-minute près. None : faux, ou déjà utilisé."""
    now = int(time.time()) // PERIOD
    found = None
    for step in (now - 1, now, now + 1):
        if hmac.compare_digest(code_at(secret, step), code) and step > after:
            found = step
    return found


def _spare(code: str) -> str:
    return "".join(c for c in code.lower() if c.isalnum())


def _spare_hash(shared: Services, code: str) -> bytes:
    return hmac.digest(
        shared.settings.ip_hash_secret.encode(), f"secours:{code}".encode(), "sha256"
    )


def is_active(db: Connection, client: UUID) -> bool:
    return bool(
        db.execute(
            "SELECT 1 FROM second_factors WHERE client_id = %s AND confirmed_at IS NOT NULL",
            [client],
        ).fetchone()
    )


def give_ticket(db: Connection, client: UUID) -> str:
    """Prouve que le mot de passe était bon. Cinq minutes, une seule fois, et rien d'autre."""
    db.execute("DELETE FROM login_tickets WHERE expires_at < now()")
    token = new_secret()
    db.execute(
        "INSERT INTO login_tickets (token_hash, client_id) VALUES (%s, %s)", [digest(token), client]
    )
    return token


def _count_wrong(shared: Services, db: Connection, client: UUID) -> None:
    """Compté avant la vérification : des essais simultanés ne passent pas au travers."""
    mark = hash_address(f"code:{client}", shared.settings.ip_hash_secret)
    db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [mark.hex()])
    wrong = db.execute(
        "SELECT count(*) AS n FROM login_failures WHERE ip_hash = %s"
        " AND failed_at > now() - interval '15 minutes'",
        [mark],
    ).fetchall()[0]["n"]
    if wrong >= MAX_WRONG:
        message = "Trop de codes faux. Réessayez dans 15 minutes."
        raise ApiError(429, "too_many_attempts", message, {"Retry-After": "900"})
    db.execute("INSERT INTO login_failures (ip_hash) VALUES (%s)", [mark])


def _use(shared: Services, client: UUID, given: str, *, spare: bool = True) -> None:
    """Accepte un code du téléphone, ou un code de secours. Chacun ne sert qu'une fois."""
    with shared.database.system() as db:
        _count_wrong(shared, db, client)
    with shared.database.system() as db:
        row = db.execute(
            "SELECT secret, last_step, spare_codes FROM second_factors WHERE client_id = %s"
            " FOR UPDATE",
            [client],
        ).fetchone()
        good = bool(row) and _accept(shared, db, client, row or {}, given, spare)
        if good:
            db.execute(
                "DELETE FROM login_failures WHERE ip_hash = %s",
                [hash_address(f"code:{client}", shared.settings.ip_hash_secret)],
            )
    if not good:
        raise ApiError(400, "wrong_code", "Code faux ou déjà utilisé. Attendez le suivant.")


def _accept(
    shared: Services, db: Connection, client: UUID, row: dict[str, Any], given: str, spare: bool
) -> bool:
    code = "".join(given.split())
    if code.isascii() and code.isdigit() and len(code) == 6:
        secret = base64.b32decode(open_sealed(shared.settings, row["secret"]))
        step = _step_of(secret, code, row["last_step"])
        if step is None:
            return False
        db.execute("UPDATE second_factors SET last_step = %s WHERE client_id = %s", [step, client])
        return True
    mark = _spare_hash(shared, _spare(given))
    if not spare or not any(hmac.compare_digest(mark, bytes(kept)) for kept in row["spare_codes"]):
        return False
    db.execute(
        "UPDATE second_factors SET spare_codes = array_remove(spare_codes, %s)"
        " WHERE client_id = %s",
        [mark, client],
    )
    return True


def _check_password(shared: Services, owner: Client, password: str) -> None:
    limit(shared.passwords, str(owner.id))
    with shared.database.system() as db:
        row = db.execute("SELECT password_hash FROM clients WHERE id = %s", [owner.id]).fetchone()
    if not password_matches(row["password_hash"] if row else None, password):
        raise ApiError(403, "wrong_current", "Le mot de passe actuel est incorrect.")


# --- Entrer ---


@router.post("/session/second", status_code=204)
def second_step(given: SecondStep, request: Request, response: Response, shared: Shared) -> None:
    limit(shared.code_checks, address(request, shared.settings))
    lost = ApiError(401, "ticket_expired", "Trop de temps a passé. Redonnez votre mot de passe.")
    with shared.database.system() as db:
        row = db.execute(
            "SELECT client_id FROM login_tickets WHERE token_hash = %s AND expires_at > now()",
            [digest(given.ticket)],
        ).fetchone()
    if row is None:
        raise lost
    _use(shared, row["client_id"], given.code)
    with shared.database.system() as db:
        if not db.execute(
            "DELETE FROM login_tickets WHERE token_hash = %s", [digest(given.ticket)]
        ).rowcount:
            raise lost
        token = open_session(db, row["client_id"], lasting=False)
    give_cookie(response, shared, token, SHORT_HOURS * 3600)


# --- Régler ---


@router.get("/second-factor")
def factor_state(owner: Owner, shared: Shared) -> FactorState:
    with shared.database.system() as db:
        row = db.execute(
            "SELECT confirmed_at, cardinality(spare_codes) AS spares FROM second_factors"
            " WHERE client_id = %s AND confirmed_at IS NOT NULL",
            [owner.id],
        ).fetchone()
    return FactorState(**row) if row else FactorState(confirmed_at=None, spares=0)


@router.post("/second-factor/start")
def start_factor(given: PasswordOnly, owner: Owner, shared: Shared) -> FactorSecret:
    """Un secret neuf, à enregistrer dans le téléphone. Rien n'est actif avant le premier code."""
    _check_password(shared, owner, given.password)
    text = base64.b32encode(secrets.token_bytes(20)).decode()
    with shared.database.system() as db:
        made = db.execute(
            "INSERT INTO second_factors AS f (client_id, secret) VALUES (%s, %s)"
            " ON CONFLICT (client_id) DO UPDATE SET secret = excluded.secret, last_step = 0,"
            " spare_codes = '{}', created_at = now() WHERE f.confirmed_at IS NULL",
            [owner.id, seal(shared.settings, text)],
        ).rowcount
    if not made:
        raise ApiError(409, "already_active", "La double vérification est déjà active.")
    label = quote(f"Tamis:{owner.email or owner.name}")
    return FactorSecret(secret=text, uri=f"otpauth://totp/{label}?secret={text}&issuer=Tamis")


@router.post("/second-factor/confirm")
def confirm_factor(given: FactorCode, request: Request, owner: Owner, shared: Shared) -> SpareCodes:
    """Le premier code prouve que le téléphone est prêt. Les autres appareils sont déconnectés."""
    _use(shared, owner.id, given.code, spare=False)
    codes = [secrets.token_hex(5) for _ in range(SPARES)]
    with shared.database.system() as db:
        if not db.execute(
            "UPDATE second_factors SET confirmed_at = now(), spare_codes = %s"
            " WHERE client_id = %s AND confirmed_at IS NULL",
            [[_spare_hash(shared, code) for code in codes], owner.id],
        ).rowcount:
            raise ApiError(409, "already_active", "La double vérification est déjà active.")
        db.execute(
            "DELETE FROM sessions WHERE client_id = %s AND token_hash <> %s",
            [owner.id, digest(request.cookies.get(COOKIE, ""))],
        )
    return SpareCodes(codes=[f"{code[:5]}-{code[5:]}" for code in codes])


@router.post("/second-factor/stop", status_code=204)
def stop_factor(given: StopFactor, owner: Owner, shared: Shared) -> None:
    _check_password(shared, owner, given.password)
    _use(shared, owner.id, given.code)
    with shared.database.system() as db:
        db.execute("DELETE FROM second_factors WHERE client_id = %s", [owner.id])
