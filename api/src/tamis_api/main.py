"""API de Tamis. Lancement : uvicorn --factory tamis_api.main:create_app"""

import asyncio
import json
import logging
import re
import secrets
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from tamis_engine.readers import Limits

from tamis_api import (
    accounts,
    backup,
    browser_errors,
    comments,
    contact,
    feedback,
    followups,
    formulas,
    goals,
    helpdesk,
    jobs,
    links,
    mailings,
    members,
    notices,
    overview,
    passkeys,
    passwords,
    postgres,
    purge,
    recipes,
    results,
    schedules,
    second_factor,
    sessions,
    status,
    visits,
)  # fmt: skip
from tamis_api.access import Services, check_address
from tamis_api.assistant import open_assistant
from tamis_api.config import Settings
from tamis_api.database import Database
from tamis_api.dispatcher import Dispatcher
from tamis_api.docs_page import docs_page
from tamis_api.errors import ApiError, body, install
from tamis_api.logs import log_failure, setup, write
from tamis_api.schemas import ErrorBody
from tamis_api.storage import open_storage

log = logging.getLogger("tamis")

VERSION = "1.0.0"
MAX_FILE = Limits().file_bytes
MAX_ANSWER = 512 * 1024  # réponses à une validation : jusqu'à plusieurs centaines de corrections
MAX_JSON = 64 * 1024
JSON_SECONDS = 10
# Une réponse ouverte dans un navigateur ne charge ni n'exécute rien.
NOTHING = b"default-src 'none'; frame-ancestors 'none'"
DESCRIPTION = """
Envoyez un fichier CSV, Excel, LibreOffice ou JSON et une question. Tamis nettoie, analyse,
puis recommande en montrant ses preuves.

1. `POST /v1/jobs` : envoyez le fichier avec votre clé. Vous recevez un numéro.
2. `GET /v1/jobs/{id}` : suivez l'état toutes les 2 à 5 secondes.
3. En mode `review`, répondez avec `POST /v1/jobs/{id}/decisions` quand l'état est
   `awaiting_review`. En mode `auto`, cette étape disparaît.
4. À l'état `completed`, lisez `GET /v1/jobs/{id}/result` et téléchargez les fichiers.

Le serveur s'endort quand personne ne l'utilise : la première réponse peut alors prendre quelques
secondes.
[Guide complet avec exemples](https://tamis-mocha.vercel.app/documentation)
"""
ERRORS = {
    401: "Clé absente, fausse ou révoquée.",
    404: "Analyse inexistante, ou appartenant à une autre clé.",
    409: "Action impossible dans l'état actuel.",
    410: "Fichiers supprimés.",
    422: "Donnée à corriger : voir `fields`.",
    429: "Quota ou limite atteint : attendez la durée de `Retry-After`.",
}


class Envelope:
    """Numéro de requête, taille maximale, en-têtes de sécurité, journal et erreurs imprévues."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = secrets.token_hex(8)
        state = scope.setdefault("state", {})
        state["request_id"] = request_id
        method, path = scope["method"], scope["path"]
        # Marge pour les autres champs du formulaire : la limite exacte est vérifiée après.
        upload = (method, path) == ("POST", "/v1/jobs")
        small = MAX_ANSWER if path.endswith(("/decisions", "/rerun")) else MAX_JSON
        allowed = MAX_FILE + 64 * 1024 if upload else small
        started, received, status, whole = time.monotonic(), 0, 0, upload

        limit_at = asyncio.get_running_loop().time() + JSON_SECONDS

        async def limited() -> Message:
            nonlocal received, whole
            # Lu en mémoire avant tout contrôle de clé : un envoi volontairement lent est coupé.
            # Une fois le corps reçu, l'attente ne guette plus que le départ du client. Un fichier
            # a son propre délai.
            try:
                async with asyncio.timeout_at(None if whole else limit_at):
                    message = await receive()
            except TimeoutError:
                raise ApiError(408, "too_slow", "L'envoi a pris trop de temps.") from None
            whole = whole or not message.get("more_body", False)
            received += len(message.get("body", b""))
            if received > allowed:
                raise ApiError(413, "too_large", "Envoi trop lourd : 10 Mo au maximum en tout.")
            return message

        async def complete(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = [
                    (b"x-request-id", request_id.encode()),
                    (b"x-content-type-options", b"nosniff"),
                    (b"referrer-policy", b"no-referrer"),
                    (b"strict-transport-security", b"max-age=31536000"),
                ]
                if not any(name == b"content-security-policy" for name, _ in message["headers"]):
                    headers.append((b"content-security-policy", NOTHING))
                if path.startswith("/v1"):
                    headers.append((b"cache-control", b"no-store"))
                message["headers"] = [*message["headers"], *headers]
            await send(message)

        try:
            await self.app(scope, limited, complete)
        except Exception as error:
            log_failure(log, error, request_id=request_id)
            if not status:
                text = "Une erreur est survenue de notre côté. Réessayez dans un instant."
                content = json.dumps(body("internal", text, request_id), ensure_ascii=False)
                await complete(
                    {
                        "type": "http.response.start",
                        "status": 500,
                        "headers": [(b"content-type", b"application/json")],
                    }
                )
                await send({"type": "http.response.body", "body": content.encode()})
        finally:
            # Les chiffres et identifiants suffisent : ni adresse complète, ni jeton.
            write(
                log, "requete", request_id=request_id, method=method,
                path=re.sub(r"[^\x20-\x7e]", "?", path)[:120], status=status,
                ms=round((time.monotonic() - started) * 1000), client_id=state.get("client_id"),
            )  # fmt: skip


def create_app(settings: Settings | None = None, *, background: bool = True) -> FastAPI:
    setup()
    settings = settings or Settings.from_env()
    database, storage = Database(settings), open_storage(settings)
    dispatcher = Dispatcher(settings, database, storage, open_assistant(settings, database))

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if background:
            dispatcher.start()
        yield
        dispatcher.stop()

    app = FastAPI(
        title="Tamis",
        version=VERSION,
        description=DESCRIPTION,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_tags=[{"name": "Analyses"}, {"name": "Accès"}, {"name": "Propriétaire"}],
    )
    app.state.services = Services(settings, database, storage, dispatcher)
    install(app)

    v1 = APIRouter(
        prefix="/v1",
        dependencies=[Depends(check_address)],
        responses={code: {"model": ErrorBody, "description": d} for code, d in ERRORS.items()},
    )
    v1.include_router(jobs.router)
    v1.include_router(links.router)
    v1.include_router(postgres.router)
    v1.include_router(formulas.router)
    v1.include_router(recipes.router)
    v1.include_router(results.router)
    v1.include_router(comments.router)
    v1.include_router(schedules.router)
    v1.include_router(followups.router)
    v1.include_router(goals.router)
    v1.include_router(accounts.router)
    v1.include_router(passwords.router)
    v1.include_router(second_factor.router)
    v1.include_router(members.router)
    v1.include_router(notices.router)
    v1.include_router(passkeys.router)
    v1.include_router(sessions.router)
    v1.include_router(contact.router)
    v1.include_router(mailings.router)
    v1.include_router(status.router)
    v1.include_router(browser_errors.router)
    v1.include_router(overview.router)
    v1.include_router(purge.router)
    v1.include_router(helpdesk.router)
    v1.include_router(feedback.router)
    v1.include_router(visits.router)
    v1.include_router(backup.router)
    app.include_router(v1)

    @app.get("/health", tags=["Service"], summary="État du service")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.add_api_route("/docs", docs_page, include_in_schema=False)

    app.add_middleware(GZipMiddleware, minimum_size=2000, compresslevel=5)
    app.add_middleware(Envelope)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
        expose_headers=["X-Request-ID", "Retry-After", "X-File-Size", "Content-Disposition"],
    )
    return app
