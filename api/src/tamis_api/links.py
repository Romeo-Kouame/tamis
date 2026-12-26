"""Lecture d'une feuille Google Sheets publique, à partir de son lien de partage.

Le lien n'est jamais suivi tel quel : seul l'identifiant du document en est tiré, et l'adresse
appelée est reconstruite chez Google.
"""

import http.client
import re
import time
from dataclasses import dataclass
from email.message import Message
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import Field
from tamis_engine.readers import Limits

from tamis_api.access import Client, Shared, limit
from tamis_api.errors import ApiError, invalid
from tamis_api.jobs import sender
from tamis_api.schemas import Input

HOST = "docs.google.com"
SHEET = re.compile(
    r"https://docs\.google\.com/spreadsheets/(?:u/\d{1,2}/)?d/(e/)?([\w-]{20,200})(?:[/?#].*)?"
)
TAB = re.compile(r"[?#&]gid=(\d{1,12})")
SECONDS = 25

router = APIRouter(tags=["Analyses"])


class SheetLink(Input):
    url: Annotated[
        str, Field(max_length=2000, description="Lien de partage d'une feuille Google Sheets.")
    ]


@dataclass(frozen=True)
class Fetched:
    name: str
    content: bytes


@router.post(
    "/sheets",
    summary="Lire une feuille Google Sheets publique",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}, "description": "La feuille, en CSV."}},
)
async def read_sheet(
    asked: SheetLink, shared: Shared, client: Annotated[Client, Depends(sender)]
) -> Response:
    """Rend un CSV, à envoyer ensuite avec `POST /v1/jobs`. Rien n'est gardé sur le serveur."""
    limit(shared.sheets, str(client.id))
    path = export_path(asked.url.strip())
    if path is None:
        raise invalid("url", "Ce lien n'est pas celui d'une feuille Google Sheets.")
    async with shared.uploads:
        found = await run_in_threadpool(fetch, path)
    return Response(
        found.content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{found.name}"'},
    )


def export_path(url: str) -> str | None:
    """L'adresse d'export du document, ou None si le lien n'en désigne pas un."""
    match = SHEET.fullmatch(url)
    if match is None:
        return None
    published, document = match.groups()
    tab = f"&gid={found[1]}" if (found := TAB.search(url)) else ""
    if published:
        return f"/spreadsheets/d/e/{document}/pub?output=csv&single=true{tab}"
    return f"/spreadsheets/d/{document}/export?format=csv{tab}"


def fetch(path: str) -> Fetched:
    host, deadline = HOST, time.monotonic() + SECONDS
    try:
        for _ in range(4):
            connection = http.client.HTTPSConnection(host, timeout=10)
            try:
                connection.request("GET", path, headers={"User-Agent": "Tamis"})
                answer = connection.getresponse()
                if answer.status in (301, 302, 303, 307, 308):
                    host, path = _next(answer.getheader("Location", ""), host)
                    continue
                return _read(answer, deadline)
            finally:
                connection.close()
    except OSError, http.client.HTTPException:
        pass
    raise ApiError(502, "sheet_unavailable", "Google Sheets n'a pas répondu. Réessayez.")


def _next(location: str, host: str) -> tuple[str, str]:
    target = urlsplit(location)
    name = target.hostname or host
    if target.scheme not in ("", "https") or not (
        name == HOST or name.endswith(".googleusercontent.com")
    ):
        raise _private()  # un document privé renvoie vers la page de connexion
    return name, target.path + (f"?{target.query}" if target.query else "")


def _read(answer: http.client.HTTPResponse, deadline: float) -> Fetched:
    if answer.status in (401, 403):
        raise _private()
    if answer.status in (400, 404, 410):
        raise ApiError(
            404, "sheet_not_found", "Cette feuille n'existe pas ou plus. Vérifiez le lien."
        )
    if answer.status != 200:
        raise ApiError(502, "sheet_unavailable", "Google Sheets n'a pas répondu. Réessayez.")
    if answer.getheader("Content-Type", "").split(";")[0].strip() != "text/csv":
        raise _private()
    limits, content = Limits(), bytearray()
    while chunk := answer.read(1 << 16):
        content += chunk
        if len(content) > limits.file_bytes:
            raise ApiError(413, "too_large", "Cette feuille dépasse 10 Mo. Réduisez-la.")
        if time.monotonic() > deadline:
            raise ApiError(504, "sheet_unavailable", "Google Sheets est trop lent. Réessayez.")
    return Fetched(_name(answer.getheader("Content-Disposition", "")), bytes(content))


def _name(disposition: str) -> str:
    """Le nom que Google donne au fichier, réduit à des lettres simples."""
    message = Message()
    message["Content-Disposition"] = disposition
    given = message.get_filename() or ""
    name = re.sub(r"[^A-Za-z0-9 ._-]+", "-", given).strip(" .-")[:80]
    return name if name.lower().endswith(".csv") and len(name) > 4 else "google-sheets.csv"


def _private() -> ApiError:
    return ApiError(
        422,
        "sheet_private",
        "Cette feuille n'est pas publique. Dans Google Sheets, ouvrez Partager, puis choisissez"
        " « Tous les utilisateurs disposant du lien ».",
    )
