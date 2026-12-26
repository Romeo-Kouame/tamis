"""Une seule forme d'erreur : {"error": {code, message, request_id, fields}}."""

import logging
from collections.abc import Mapping, Sequence
from typing import Any

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from tamis_api.logs import log_failure

log = logging.getLogger("tamis")


class ApiError(HTTPException):
    def __init__(
        self, status: int, code: str, message: str, headers: Mapping[str, str] | None = None
    ) -> None:
        super().__init__(status, message, dict(headers or {}))
        self.code = code


def not_found() -> ApiError:
    # Même réponse pour une tâche inexistante et pour celle d'un autre client.
    return ApiError(404, "not_found", "Cet élément n'existe pas ou n'est pas à vous.")


def invalid(field: str, message: str) -> RequestValidationError:
    return RequestValidationError([{"loc": (field,), "type": "refused", "msg": message}])


MESSAGES = {
    "missing": "Ce champ est obligatoire.",
    "extra_forbidden": "Ce champ n'existe pas.",
    "string_too_long": "Ce texte est trop long.",
    "string_too_short": "Ce texte est trop court.",
    "string_pattern_mismatch": "Ce texte contient des caractères non acceptés.",
    "json_invalid": "Le corps de la requête n'est pas du JSON valide.",
    "uuid_parsing": "Cet identifiant n'est pas valide.",
}
KNOWN = {
    400: ("bad_request", "Requête illisible."),
    404: ("not_found", "Cette adresse n'existe pas."),
    405: ("method_not_allowed", "Cette méthode n'est pas acceptée ici."),
}


def body(
    code: str, message: str, request_id: str, fields: Sequence[Mapping[str, Any]] = ()
) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message, "request_id": request_id}
    if fields:
        error["fields"] = list(fields)
    return {"error": error}


def install(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def refused(request: Request, error: HTTPException) -> JSONResponse:
        if isinstance(error, ApiError):
            code, message = error.code, str(error.detail)
        else:
            code, message = KNOWN.get(error.status_code, ("error", "Requête refusée."))
        return JSONResponse(
            body(code, message, request.state.request_id), error.status_code, error.headers
        )

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
        fields = []
        for problem in error.errors():
            place = [str(p) for p in problem["loc"]]
            if place[:1] in (["body"], ["query"], ["path"], ["header"]):
                del place[0]  # la partie de la requête, pas un champ
            kind = problem["type"]
            message = problem["msg"] if kind == "refused" else MESSAGES.get(kind)
            allowed = (problem.get("ctx") or {}).get("expected")
            if message is None:
                message = f"Valeurs acceptées : {allowed}." if allowed else "Valeur non acceptée."
            fields.append({"field": ".".join(place), "message": message})
        content = body(
            "invalid_request",
            "Certaines données sont à corriger.",
            request.state.request_id,
            fields,
        )
        return JSONResponse(content, 422)

    @app.exception_handler(psycopg.OperationalError)
    async def database_down(request: Request, error: psycopg.OperationalError) -> JSONResponse:
        log_failure(log, error, request_id=request.state.request_id)
        message = "La base de données ne répond pas. Réessayez dans quelques secondes."
        content = body("unavailable", message, request.state.request_id)
        return JSONResponse(content, 503, {"Retry-After": "5"})
