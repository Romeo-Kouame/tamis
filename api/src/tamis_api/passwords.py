"""Entrer avec son adresse et son mot de passe ; en choisir un, ou le changer."""

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

from tamis_api.access import COOKIE, Client, Member, RelayOnly, Services, Shared, address, limit
from tamis_api.database import Connection
from tamis_api.errors import ApiError, invalid
from tamis_api.schemas import Login, NewPassword, SecondNeeded
from tamis_api.second_factor import give_ticket, is_active
from tamis_api.security import digest, hash_address, hash_password, password_matches
from tamis_api.sessions import SHORT_HOURS, give_cookie, open_session, welcome

MAX_FAILURES = 5  # par adresse Internet, en 15 minutes
MAX_MAIL_FAILURES = 20  # par adresse e-mail : des essais venus de partout s'arrêtent aussi
router = APIRouter()


@router.post(
    "/session", status_code=204, tags=["Propriétaire"], summary="Se connecter", response_model=None,
    responses={200: {"model": SecondNeeded, "description": "Un code du téléphone est attendu."}},
)  # fmt: skip
def log_in(login: Login, request: Request, response: Response, shared: Shared) -> Response | None:
    """La même réponse pour une adresse inconnue, un compte sans mot de passe ou un mot faux."""
    email = login.email.strip().lower().replace("\0", "")
    secret = shared.settings.ip_hash_secret
    place = hash_address(address(request, shared.settings), secret)
    tried = [place, hash_address(f"mail:{email}", secret)]
    # L'essai est compté avant la vérification : des essais simultanés ne passent pas au travers.
    with shared.database.system() as db:
        for mark, most in zip(tried, (MAX_FAILURES, MAX_MAIL_FAILURES), strict=True):
            _count_try(db, mark, most)
        found = db.execute(
            "SELECT id, kind, password_hash FROM clients WHERE kind <> 'key' AND email = %s",
            [email],
        ).fetchone()
    stored = found["password_hash"] if found else None
    if not password_matches(stored, login.password) or found is None:
        raise wrong_credentials()
    lasting = login.remember and found["kind"] == "account"
    with shared.database.system() as db:
        db.execute("DELETE FROM login_failures WHERE ip_hash = ANY(%s)", [tried])
        # Le mot de passe a pu changer pendant la vérification : l'ancien n'ouvre plus rien.
        still = db.execute(
            "SELECT revoked_at FROM clients WHERE id = %s AND password_hash = %s FOR UPDATE",
            [found["id"], stored],
        ).fetchone()
        token = ticket = ""
        if still and found["kind"] == "owner" and is_active(db, found["id"]):
            ticket = give_ticket(db, found["id"])
        elif still and still["revoked_at"] is None:
            token = open_session(db, found["id"], lasting)
    if still is None:
        raise wrong_credentials()
    if ticket:
        return JSONResponse(SecondNeeded(ticket=ticket).model_dump())
    if not token:
        message = "Ce compte est bloqué. Écrivez à l'auteur depuis la page Contact."
        raise ApiError(403, "blocked", message)
    if found["kind"] == "owner":
        give_cookie(response, shared, token, SHORT_HOURS * 3600)
    else:
        welcome(response, shared, token, lasting)
    return None


def _count_try(db: Connection, mark: bytes, most: int) -> None:
    db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [mark.hex()])
    failures = db.execute(
        "SELECT count(*) AS n FROM login_failures WHERE ip_hash = %s"
        " AND failed_at > now() - interval '15 minutes'",
        [mark],
    ).fetchall()[0]["n"]
    if failures >= most:
        message = "Trop de tentatives. Réessayez dans 15 minutes."
        raise ApiError(429, "too_many_attempts", message, {"Retry-After": "900"})
    db.execute("INSERT INTO login_failures (ip_hash) VALUES (%s)", [mark])


def wrong_credentials() -> ApiError:
    return ApiError(401, "wrong_credentials", "Adresse ou mot de passe incorrect.")


@router.post("/password", status_code=204, include_in_schema=False, dependencies=[RelayOnly])
def choose_password(
    asked: NewPassword, request: Request, response: Response, member: Member, shared: Shared
) -> None:
    """Le premier, ou un nouveau. Un nouveau demande l'ancien, ou une connexion toute fraîche.
    Donné, l'ancien est toujours vérifié.

    Les autres appareils sont déconnectés : l'ancien mot de passe a pu fuir.
    """
    limit(shared.passwords, str(member.id))
    if member.kind != "account":
        raise ApiError(403, "accounts_only", "Ce mot de passe ne se change pas ici.")
    _check_strength(asked.password, member)
    here = digest(request.cookies.get(COOKIE, ""))
    with shared.database.system() as db:
        row = db.execute(
            "SELECT c.password_hash, s.created_at > now() - interval '15 minutes' AS fresh"
            " FROM clients c JOIN sessions s ON s.client_id = c.id"
            " WHERE c.id = %s AND s.token_hash = %s",
            [member.id, here],
        ).fetchone()
    if row is None:
        raise wrong_credentials()
    if row["password_hash"] and (asked.current is not None or not row["fresh"]):
        _check_current(shared, row["password_hash"], asked.current)
    hashed = hash_password(asked.password)
    with shared.database.system() as db:
        db.execute("UPDATE clients SET password_hash = %s WHERE id = %s", [hashed, member.id])
        db.execute(
            "DELETE FROM sessions WHERE client_id = %s AND token_hash <> %s", [member.id, here]
        )


def _check_current(shared: Services, stored: str, given: str | None) -> None:
    if given is None:
        message = "Donnez aussi votre mot de passe actuel."
        raise ApiError(403, "current_needed", message)
    if not password_matches(stored, given):
        raise ApiError(403, "wrong_current", "Le mot de passe actuel est incorrect.")


def _check_strength(password: str, member: Client) -> None:
    """Assez long, et pas évident. Aucune règle de majuscule ou de signe : elles n'aident pas."""
    name = (member.email or "").split("@")[0]
    if len(set(password)) < 5 or (len(name) > 3 and name in password.lower()):
        raise invalid("password", "Mot de passe trop facile à deviner. Essayez une petite phrase.")
