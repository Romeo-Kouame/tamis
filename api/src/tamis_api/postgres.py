"""Lire une table d'une base PostgreSQL, en lecture seule, à la place d'un fichier.

Les identifiants servent à cette demande, puis disparaissent : ni la base, ni le journal, ni le
stockage ne les voient. La table devient un CSV, envoyé ensuite comme n'importe quel fichier.
"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import Field, SecretStr

from tamis_api.access import Client, Services, Shared, limit
from tamis_api.dispatcher import harmless_environment
from tamis_api.errors import ApiError
from tamis_api.jobs import sender
from tamis_api.schemas import Input, PostgresTables

SECONDS = 45
# Un seul nom : une adresse commençant par « / » ou une liste changerait le sens de la connexion.
HOST = r"^[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$"
Name = Annotated[str, Field(min_length=1, max_length=63, pattern=r"^[^\x00-\x1f\x7f]+$")]
REFUSALS: dict[str, tuple[int, str, str]] = {
    "private": (
        422, "postgres_private",
        "Cette adresse n'est pas joignable depuis Internet. Donnez l'adresse publique de la base.",
    ),
    "unreachable": (
        502, "postgres_unreachable",
        "La base ne répond pas. Vérifiez l'adresse, le port, et qu'elle accepte les connexions"
        " venues d'Internet.",
    ),
    "denied": (
        422, "postgres_denied",
        "La base a refusé l'entrée. Vérifiez le nom de la base, l'utilisateur et le mot de passe.",
    ),
    "certificate": (
        422, "postgres_certificate",
        "Rien ne prouve que ce serveur est bien le vôtre : son certificat n'est pas reconnu.",
    ),
    "no_ssl": (
        422, "postgres_no_ssl",
        "Cette base n'accepte pas les connexions chiffrées. Vos données circuleraient en clair :"
        " Tamis s'arrête là.",
    ),
    "unknown_table": (
        422, "postgres_unknown_table", "Cette table ou l'une de ses colonnes n'existe plus."
    ),
    "forbidden_table": (
        422, "postgres_forbidden", "Cet utilisateur n'a pas le droit de lire cette table."
    ),
    "too_large": (
        413, "too_large",
        "Cette table dépasse 10 Mo. Gardez moins de colonnes, ou créez une vue qui filtre les"
        " lignes utiles.",
    ),
    "too_slow": (504, "postgres_slow", "La base met trop de temps à répondre. Réessayez."),
    "failed": (502, "postgres_failed", "La lecture a échoué. Réessayez."),
}  # fmt: skip

router = APIRouter(prefix="/postgres", tags=["Analyses"])


class Database(Input):
    host: str = Field(pattern=HOST, examples=["base.exemple.com"])
    port: int = Field(default=5432, ge=1024, le=65535)
    database: Name
    user: Name
    password: SecretStr = Field(max_length=300)
    trust: bool = Field(
        default=False,
        description="Accepter un certificat non reconnu : la connexion reste chiffrée, mais rien ne"
        " prouve l'identité du serveur.",
    )


class Table(Database):
    # Trois champs de plus, pour la table à lire.
    schema_name: Name = Field(alias="schema")
    table: Name
    columns: Annotated[list[Name], Field(min_length=1, max_length=200)]


@router.post("/tables", summary="Lister les tables d'une base PostgreSQL")
async def list_tables(
    asked: Database, shared: Shared, client: Annotated[Client, Depends(sender)]
) -> PostgresTables:
    """Lecture seule. Utilisez un compte qui n'a que le droit de lire. Rien n'est gardé."""
    answer, _ = await _read(shared, client, asked, {"action": "tables"})
    return PostgresTables.model_validate(answer)


@router.post(
    "/table",
    summary="Lire une table PostgreSQL",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}, "description": "La table, en CSV."}},
)
async def read_table(
    asked: Table, shared: Shared, client: Annotated[Client, Depends(sender)]
) -> Response:
    """Rend un CSV, à envoyer ensuite avec `POST /v1/jobs`. Rien n'est gardé sur le serveur."""
    wanted = {
        "action": "table", "schema": asked.schema_name, "table": asked.table,
        "columns": asked.columns,
    }  # fmt: skip
    _, content = await _read(shared, client, asked, wanted)
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", asked.table).strip("-.")[:80] or "table"
    return Response(
        content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}.csv"'},
    )


async def _read(
    shared: Services, client: Client, database: Database, wanted: dict[str, Any]
) -> tuple[dict[str, Any], bytes]:
    limit(shared.postgres, str(client.id))
    request = {
        **wanted, "host": database.host, "port": database.port, "database": database.database,
        "user": database.user, "password": database.password.get_secret_value(),
        "trust": database.trust, "private": not shared.settings.online,
    }  # fmt: skip
    async with shared.postgres_turn:
        answer, content = await run_in_threadpool(_run, json.dumps(request))
    if code := answer.get("error"):
        status, name, message = REFUSALS.get(code, REFUSALS["failed"])
        raise ApiError(status, name, message)
    return answer, content


def _run(request: str) -> tuple[dict[str, Any], bytes]:
    with tempfile.TemporaryDirectory(prefix="tamis-base-", ignore_cleanup_errors=True) as root:
        folder = Path(root)
        try:
            subprocess.run(  # noqa: S603
                [sys.executable, "-m", "tamis_api.postgres_reader", root],
                input=request,
                text=True,
                encoding="utf-8",
                env=harmless_environment(),
                timeout=SECONDS,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,  # une erreur pourrait citer l'adresse ou l'utilisateur
                check=False,
            )
            answer = json.loads((folder / "answer.json").read_text(encoding="utf-8"))
        except subprocess.TimeoutExpired:
            return {"error": "too_slow"}, b""
        except OSError, ValueError:
            return {"error": "failed"}, b""
        table = folder / "table.csv"
        return answer, table.read_bytes() if table.exists() else b""
