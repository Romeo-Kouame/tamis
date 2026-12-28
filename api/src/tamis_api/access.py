"""Qui fait la requête : une clé, une personne connectée, ou un jeton de fichier."""

import asyncio
import hmac
from dataclasses import dataclass
from ipaddress import IPv4Address, ip_address, ip_network
from typing import Annotated
from uuid import UUID
from weakref import WeakValueDictionary

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from tamis_api.assistant import Helper, open_helper
from tamis_api.config import Settings
from tamis_api.database import Connection, Database
from tamis_api.dispatcher import Dispatcher
from tamis_api.errors import ApiError
from tamis_api.security import FILE_PREFIX, KEY_PREFIX, SECRET, RateLimiter, digest
from tamis_api.storage import Storage

COOKIE = "tamis_session"
bearer = HTTPBearer(auto_error=False, description="Votre clé, qui commence par `tamis_`.")


class Services:
    """Ce que partagent toutes les requêtes."""

    def __init__(
        self, settings: Settings, database: Database, storage: Storage, dispatcher: Dispatcher
    ) -> None:
        self.settings = settings
        self.database = database
        self.storage = storage
        self.dispatcher = dispatcher
        self.uploads = asyncio.Semaphore(3)
        # Un envoi à la fois par client : une clé ne peut pas occuper les trois places.
        self.sending: WeakValueDictionary[UUID, asyncio.Lock] = WeakValueDictionary()
        self.per_client = RateLimiter(60)
        self.per_sender = RateLimiter(60, 3600)  # fichiers reçus, même refusés
        self.per_address = RateLimiter(120)
        self.helper: Helper | None = open_helper(settings, database)
        self.questions = RateLimiter(30, 3600)
        self.votes = RateLimiter(30, 3600)
        self.open_questions = RateLimiter(5, 3600)
        self.ai_choices = RateLimiter(20, 3600)
        self.key_requests = RateLimiter(3, 3600)
        self.messages = RateLimiter(3, 3600)
        self.subscriptions = RateLimiter(6, 3600)
        self.browser_errors = RateLimiter(20, 3600)
        self.codes = RateLimiter(10, 3600)
        self.code_checks = RateLimiter(30, 3600)
        self.passkeys = RateLimiter(60, 3600)
        self.passwords = RateLimiter(10, 3600)
        self.sheets = RateLimiter(30, 3600)
        self.comments = RateLimiter(10, 3600)
        self.postgres = RateLimiter(20, 3600)
        self.postgres_turn = asyncio.Semaphore(1)  # une base lue à la fois : peu de mémoire


def services(request: Request) -> Services:
    found: Services = request.app.state.services
    return found


Shared = Annotated[Services, Depends(services)]


@dataclass(frozen=True)
class Client:
    id: UUID
    kind: str  # owner, key ou account
    name: str
    daily_quota: int | None
    email: str | None = None

    @property
    def owner(self) -> bool:
        return self.kind == "owner"


def _relayed(request: Request, settings: Settings) -> bool:
    """Vrai si la requête vient du serveur de l'interface, qui partage un secret avec l'API."""
    given = request.headers.get("x-relay-secret", "")
    return hmac.compare_digest(given.encode(), settings.relay_secret.encode())


def address(request: Request, settings: Settings) -> str:
    seen = _address(request, settings)
    try:
        ip = ip_address(seen)
    except ValueError:
        return seen
    if isinstance(ip, IPv4Address):
        return str(ip)
    # Un abonné IPv6 reçoit des milliards d'adresses : elles comptent pour une seule.
    return str(ip.ipv4_mapped or ip_network((ip, 64), strict=False))


def _address(request: Request, settings: Settings) -> str:
    if _relayed(request, settings):
        return request.headers.get("x-visitor-ip", "relais")
    if settings.online and (seen := request.headers.get("x-real-ip")):  # posée par Railway
        return seen
    return request.client.host if request.client else "inconnue"


def limit(limiter: RateLimiter, identity: str) -> None:
    if wait := limiter.wait_seconds(identity):
        raise ApiError(
            429, "too_many_requests", "Trop de requêtes. Patientez.", {"Retry-After": str(wait)}
        )


def shared_limit(db: Connection, settings: Settings) -> int:
    """Analyses par jour, tous comptes réunis. Ce que le propriétaire accorde en plus à quelqu'un
    s'y ajoute : sinon, son nombre plus grand ne servirait à rien."""
    extra = db.execute(
        "SELECT coalesce(sum(greatest(daily_quota - %s, 0)), 0)::int AS n FROM clients"
        " WHERE kind = 'account' AND revoked_at IS NULL",
        [settings.account_daily_jobs],
    ).fetchall()[0]["n"]
    return settings.accounts_daily_jobs + int(extra)


def unauthorized() -> ApiError:
    message = "Clé absente, fausse ou révoquée."
    return ApiError(401, "unauthorized", message, {"WWW-Authenticate": "Bearer"})


def check_address(request: Request, shared: Shared) -> None:
    limit(shared.per_address, address(request, shared.settings))


def current_client(
    request: Request,
    shared: Shared,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Client:
    secret = credentials.credentials if credentials else None
    if secret is None and _relayed(request, shared.settings):
        # Le cookie n'est accepté que par le relais : un autre site ne peut pas s'en servir.
        client = _from_session(shared, request.cookies.get(COOKIE))
    else:
        client = _from_key(shared, secret)
    if client is None:
        raise unauthorized()
    limit(shared.per_client, str(client.id))
    request.state.client_id = str(client.id)
    return client


def _from_key(shared: Services, key: str | None) -> Client | None:
    if not key or not key.startswith(KEY_PREFIX) or not SECRET.fullmatch(key):
        return None
    with shared.database.system() as db:
        row = db.execute(
            "SELECT id, name, daily_quota,"
            " coalesce(last_used_at < now() - interval '1 minute', true) AS stale FROM clients"
            " WHERE key_hash = %s AND kind = 'key' AND revoked_at IS NULL",
            [digest(key)],
        ).fetchone()
        if row and row["stale"]:
            db.execute("UPDATE clients SET last_used_at = now() WHERE id = %s", [row["id"]])
    return Client(row["id"], "key", row["name"], row["daily_quota"]) if row else None


def _from_session(shared: Services, token: str | None) -> Client | None:
    if not token:
        return None
    with shared.database.system() as db:
        row = db.execute(
            "SELECT c.id, c.kind, c.name, c.daily_quota, c.email"
            " FROM sessions s JOIN clients c ON c.id = s.client_id"
            " WHERE s.token_hash = %s AND s.expires_at > now() AND c.revoked_at IS NULL",
            [digest(token)],
        ).fetchone()
    return Client(**row) if row else None


def use_file_token(
    shared: Services, token: str | None, job: UUID | None, file_type: str | None
) -> Client | None:
    """Consomme un jeton : il ne sert qu'une fois, et seulement pour ce qu'il autorise."""
    if not token or not token.startswith(FILE_PREFIX) or not SECRET.fullmatch(token):
        return None
    with shared.database.system() as db:
        row = db.execute(
            "WITH used AS (DELETE FROM file_tokens WHERE token_hash = %s AND expires_at > now()"
            "  AND job_id IS NOT DISTINCT FROM %s::uuid AND file_type IS NOT DISTINCT FROM %s::text"
            "  RETURNING client_id)"
            " SELECT c.id, c.kind, c.name, c.daily_quota FROM clients c JOIN used"
            " ON c.id = used.client_id WHERE c.revoked_at IS NULL",
            [digest(token), job, file_type],
        ).fetchone()
    if row is None:
        return None
    return Client(row["id"], row["kind"], row["name"], row["daily_quota"])


def current_owner(client: Annotated[Client, Depends(current_client)]) -> Client:
    if not client.owner:
        raise ApiError(403, "owner_only", "Cette action est réservée au propriétaire.")
    return client


def current_member(client: Annotated[Client, Depends(current_client)]) -> Client:
    """Quelqu'un qui passe par le site : le propriétaire ou un compte."""
    if client.kind == "key":
        raise ApiError(403, "session_only", "Cette action se fait depuis le site.")
    return client


Anyone = Annotated[Client, Depends(current_client)]
Owner = Annotated[Client, Depends(current_owner)]
Member = Annotated[Client, Depends(current_member)]


def _check_relay(request: Request, shared: Shared) -> None:
    """Réservé au site : l'adresse du visiteur qu'il transmet sert à limiter les abus."""
    if not _relayed(request, shared.settings):
        raise ApiError(404, "not_found", "Adresse inconnue.")


RelayOnly = Depends(_check_relay)


def _check_maintenance(
    shared: Shared,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> None:
    """Purge et sauvegarde : le jeton partagé avec GitHub Actions. Non réglé, tout est refusé."""
    expected = shared.settings.maintenance_token
    given = credentials.credentials if credentials else ""
    if not expected or not hmac.compare_digest(given.encode(), expected.encode()):
        raise unauthorized()


MaintenanceOnly = Depends(_check_maintenance)
