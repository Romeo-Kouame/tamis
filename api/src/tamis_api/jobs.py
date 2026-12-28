"""Tâches : envoi, suivi, validation, résultats, téléchargements et suppression."""

import asyncio
import base64
import hashlib
import json
import logging
import re
import tempfile
import threading
from collections.abc import Iterator
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Annotated, Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Body, Depends, Header, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
from starlette.datastructures import UploadFile
from tamis_engine.assembly import MAX_PARTS
from tamis_engine.errors import FileRejected
from tamis_engine.export_names import EXPORTS
from tamis_engine.filters import aggregate, shown
from tamis_engine.readers import check_file

from tamis_api.access import (
    Anyone,
    Client,
    Services,
    Shared,
    bearer,
    current_client,
    limit,
    shared_limit,
    unauthorized,
    use_file_token,
)
from tamis_api.database import Connection
from tamis_api.dispatcher import MESSAGES, SOURCES
from tamis_api.errors import ApiError, invalid, not_found
from tamis_api.formulas import check_formulas, columns_of
from tamis_api.logs import log_failure
from tamis_api.recipes import remember
from tamis_api.schemas import (
    Answer,
    AssemblyAnswer,
    CorrectionAnswer,
    CorrectionsAnswer,
    FileType,
    Job,
    JobOptions,
    JobPage,
    QueryResult,
    QueryRow,
    Rerun,
    Selection,
    SheetAnswer,
    TypesAnswer,
)
from tamis_api.schemas import Query as DashboardQuery
from tamis_api.storage import Missing, Storage, read

log = logging.getLogger("tamis")
MAX_QUEUED = 5
MAX_WAITING = 3  # par client, pour laisser de la place aux autres
MAX_RERUNS = 10  # par analyse : une relance ne compte pas dans le quota du jour
UPLOAD_SECONDS = 240
FILES: dict[FileType, tuple[str, str]] = {
    "csv": ("clean.csv", "text/csv; charset=utf-8"),
    "parquet": ("export.parquet", "application/vnd.apache.parquet"),
    "pdf": ("report.pdf", "application/pdf"),
    "pptx": (
        "slides.pptx",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ),
    "journal": ("journal.json", "application/json"),
}
REFUSED = {"too_large": 413, "too_large_unzipped": 413, "empty_file": 422}
COLUMNS = (
    "SELECT id, status, step, waiting_for, mode, objective, ai_enabled, file_name, file_format,"
    " file_bytes, row_count, quality_before, quality_after, error_code, created_at, queued_at,"
    " finished_at, expires_at, request_hash, reruns,"
    " (files_deleted_at IS NOT NULL OR coalesce(expires_at <= now(), false)) AS gone FROM jobs"
)

router = APIRouter(prefix="/jobs", tags=["Analyses"])


# --- Envoi ---


async def sender(request: Request, shared: Shared) -> Client:
    """Une clé, une session, ou un jeton d'envoi obtenu par le propriétaire."""
    credentials = await bearer(request)
    token = credentials.credentials if credentials else None
    client = await run_in_threadpool(use_file_token, shared, token, None, None)
    if client is None:
        return await run_in_threadpool(current_client, request, shared, credentials)
    request.state.client_id = str(client.id)
    return client


UPLOAD_DOC = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["file"],
                    "properties": {
                        "file": {
                            "type": "array",
                            "items": {"type": "string", "format": "binary"},
                            "maxItems": MAX_PARTS,
                            "description": "CSV, .xlsx, .ods ou .json, 10 Mo au maximum en tout."
                            " Plusieurs fichiers sont réunis en un seul tableau.",
                        },
                        **JobOptions.model_json_schema()["properties"],
                    },
                }
            }
        },
    }
}


@router.post(
    "",
    status_code=202,
    summary="Envoyer un fichier à analyser",
    openapi_extra=UPLOAD_DOC,
    responses={200: {"model": Job, "description": "Déjà reçu avec cette `Idempotency-Key`."}},
)
async def create_job(
    request: Request,
    response: Response,
    shared: Shared,
    client: Annotated[Client, Depends(sender)],
    idempotency_key: Annotated[
        str | None,
        Header(
            max_length=100,
            pattern=r"^[\x21-\x7e]+$",
            description="Texte unique choisi par vous. En cas de nouvel essai, la même valeur évite"
            " de créer une deuxième analyse.",
        ),
    ] = None,
) -> Job:
    """L'analyse continue ensuite sur le serveur : suivez-la avec `GET /v1/jobs/{id}`."""
    limit(shared.per_sender, str(client.id))
    # Le corps n'est lu qu'ici, une fois le client reconnu.
    turn = shared.sending.setdefault(client.id, asyncio.Lock())
    async with turn, shared.uploads:
        with tempfile.TemporaryDirectory(prefix="tamis-envoi-") as folder:
            paths: list[Path] = []
            names: list[str] = []
            try:
                async with (
                    asyncio.timeout(UPLOAD_SECONDS),
                    request.form(max_files=MAX_PARTS, max_fields=10, max_part_size=10_000) as form,
                ):
                    files = [file for file in form.getlist("file") if isinstance(file, UploadFile)]
                    if not files or len(files) != len(form.getlist("file")):
                        raise invalid("file", "Joignez un fichier CSV, .xlsx, .ods ou .json.")
                    options = _options({k: v for k, v in form.multi_items() if k != "file"})
                    for i, file in enumerate(files):
                        paths.append(Path(folder) / (f"source-{i}" if i else "source"))
                        names.append(_other_name(_file_name(file.filename or ""), names))
                        await run_in_threadpool(_copy, file, paths[-1])
            except TimeoutError:
                raise ApiError(408, "too_slow", "L'envoi a pris trop de temps.") from None
            job, created = await run_in_threadpool(
                register, shared, client, paths, names, options, idempotency_key
            )
    if not created:
        response.status_code = 200
    response.headers["Location"] = f"/v1/jobs/{job.id}"
    return job


def _options(fields: dict[str, Any]) -> JobOptions:
    try:
        return JobOptions.model_validate(fields)
    except ValidationError as error:
        raise RequestValidationError(error.errors()) from None


def _copy(file: UploadFile, target: Path) -> None:
    with target.open("wb") as out:
        while chunk := file.file.read(1024 * 1024):
            out.write(chunk)


def _file_name(sent: str) -> str:
    """Affiché seulement : il ne sert jamais de chemin."""
    name = PurePosixPath(sent.replace("\\", "/")).name.encode("utf-8", "ignore").decode()
    return "".join(c for c in name if c.isprintable()).strip()[-255:] or "fichier"


def _other_name(name: str, used: list[str]) -> str:
    """Deux fichiers du même nom, venus de deux dossiers, doivent rester distincts."""
    found, n = name, 2
    while found in used:
        stem, dot, extension = name.rpartition(".")
        found = f"{stem} ({n}){dot}{extension}" if stem else f"{name} ({n})"
        n += 1
    return found


def _checked(path: Path, name: str | None) -> str:
    try:
        return check_file(path)
    except FileRejected as error:
        message = f"« {name} » : {error.message}" if name else error.message
        raise ApiError(REFUSED.get(error.code, 415), error.code, message) from None


def register(
    shared: Services,
    client: Client,
    paths: list[Path],
    names: list[str],
    options: JobOptions,
    idempotency_key: str | None,
    schedule: UUID | None = None,
) -> tuple[Job, bool]:
    several = len(paths) > 1
    if several and options.sheet:
        raise invalid("sheet", "Une feuille se choisit seulement pour un fichier envoyé seul.")
    formats = [
        _checked(path, name if several else None) for path, name in zip(paths, names, strict=True)
    ]
    name = names[0]
    if several:
        others = f"{len(names) - 1} autre{'s' * (len(names) > 2)}"
        name = f"{name[-220:]} et {others}"
    digests = []
    for path in paths:
        with path.open("rb") as source:
            digests.append(hashlib.file_digest(source, "sha256"))
    sha256 = digests[0] if not several else hashlib.sha256(b"".join(d.digest() for d in digests))
    request_hash = hashlib.sha256(
        json.dumps(
            [sha256.hexdigest(), names if several else name, options.model_dump()], sort_keys=True
        ).encode()
    ).digest()
    if idempotency_key:
        with shared.database.client(client.id) as db:
            if job := _existing(db, client, idempotency_key, request_hash):
                return job, False

    id_, created = uuid4(), False
    try:
        for path in paths:
            shared.storage.put(id_, path.name, path)
        if several:
            listed = paths[0].with_name(SOURCES)
            listed.write_text(json.dumps(names), encoding="utf-8")
            shared.storage.put(id_, SOURCES, listed)
        with shared.database.client(client.id) as db:
            # Une création à la fois : la place dans la file est comptée exactement.
            db.execute("SELECT pg_advisory_xact_lock(7101)")
            if idempotency_key and (job := _existing(db, client, idempotency_key, request_hash)):
                return job, False
            with shared.database.system() as system:
                queued = system.execute(
                    "SELECT count(*) AS n FROM jobs WHERE status = 'queued'"
                ).fetchall()[0]["n"]
            _check_share(db, client)
            if queued >= MAX_QUEUED:
                message = "Le serveur est occupé. Réessayez dans quelques minutes."
                raise ApiError(429, "server_busy", message, {"Retry-After": "30"})
            _count_usage(shared, db, client)
            days = shared.settings.retention_days
            db.execute(
                "INSERT INTO jobs (id, client_id, mode, objective, ai_enabled, file_name,"
                " file_format, file_bytes, file_sha256, idempotency_key, schedule_id, request_hash,"
                " expires_at)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now() + %s)",
                [
                    id_, client.id, options.mode, options.objective or None, options.ai, name,
                    formats[0], sum(path.stat().st_size for path in paths), sha256.digest(),
                    idempotency_key, schedule, request_hash,
                    None if days is None else timedelta(days=days),
                ],
            )  # fmt: skip
            if options.sheet:
                _add_review(db, id_, "sheet", {"sheet": options.sheet})
            job = _view(shared, _find(db, id_))
        created = True
    finally:
        if not created:
            shared.storage.delete(id_)
    shared.dispatcher.wake()
    return job, True


def _existing(db: Connection, client: Client, key: str, request_hash: bytes) -> Job | None:
    row = db.execute(
        COLUMNS + " WHERE client_id = %s AND idempotency_key = %s", [client.id, key]
    ).fetchone()
    if row is None:
        return None
    if row["request_hash"] != request_hash:
        raise ApiError(
            409,
            "idempotency_conflict",
            "Cette Idempotency-Key a déjà servi pour une autre demande.",
        )
    return _view(None, row)


def _check_share(db: Connection, client: Client) -> None:
    """Sous le verrou 7101 : un client ne remplit pas la file, ni en envoyant, ni en validant."""
    queued = db.execute(
        "SELECT count(*) AS n FROM jobs WHERE client_id = %s AND status = 'queued'", [client.id]
    ).fetchall()[0]["n"]
    if queued >= MAX_WAITING:
        message = f"Vous avez déjà {MAX_WAITING} analyses en attente. Réessayez ensuite."
        raise ApiError(429, "server_busy", message, {"Retry-After": "30"})


def _count_usage(shared: Services, db: Connection, client: Client) -> None:
    counted = db.execute(
        "INSERT INTO usage_daily AS u (client_id, jobs) VALUES (%(id)s, 1)"
        " ON CONFLICT (client_id, day) DO UPDATE SET jobs = u.jobs + 1"
        " WHERE %(quota)s::int IS NULL OR u.jobs < %(quota)s RETURNING jobs",
        {"id": client.id, "quota": client.daily_quota},
    ).fetchone()
    if counted is None:
        raise _until_midnight(
            "quota_reached", f"Vous avez utilisé vos {client.daily_quota} analyses du jour."
        )
    if client.kind != "account":
        return
    with shared.database.system() as system:
        open_ = system.execute(
            "INSERT INTO accounts_daily AS a (jobs) VALUES (1)"
            " ON CONFLICT (day) DO UPDATE SET jobs = a.jobs + 1 WHERE a.jobs < %s RETURNING jobs",
            [shared_limit(system, shared.settings)],
        ).fetchone()
    if open_ is None:
        message = (
            "Tamis a fait toutes les analyses gratuites du jour. Votre compteur n'a pas bougé."
        )
        raise _until_midnight("site_quota_reached", message)


def _until_midnight(code: str, message: str) -> ApiError:
    now = datetime.now(UTC)
    midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    wait = str(int((midnight - now).total_seconds()) + 1)
    return ApiError(
        429, code, f"{message} Le compteur repart à minuit (UTC).", {"Retry-After": wait}
    )


def _add_review(db: Connection, job: UUID, kind: str, answer: dict[str, Any]) -> None:
    db.execute(
        "INSERT INTO job_reviews (job_id, kind, answer) VALUES (%s, %s, %s)",
        [job, kind, json.dumps(answer)],
    )


# --- Suivi ---


def _find(db: Connection, job: UUID) -> dict[str, Any]:
    row = db.execute(COLUMNS + " WHERE id = %s", [job]).fetchone()
    if row is None:
        raise not_found()
    return row


def _view(shared: Services | None, row: dict[str, Any]) -> Job:
    status = "expired" if row["gone"] else row["status"]
    position = error = None
    if shared and status == "queued":
        with shared.database.system() as db:
            position = db.execute(
                "SELECT count(*) + 1 AS n FROM jobs WHERE status = 'queued' AND queued_at < %s",
                [row["queued_at"]],
            ).fetchall()[0]["n"]
    if status == "failed" or (status == "completed" and row["error_code"]):
        message = MESSAGES.get(row["error_code"], "Ce fichier n'a pas pu être analysé.")
        error = {"code": row["error_code"], "message": message}
        if shared:
            with suppress(Missing):
                kept = json.loads(read(shared.storage, row["id"], "error.json"))
                if kept["code"] == error["code"]:  # sinon, c'est l'erreur d'une relance d'avant
                    error = kept
    return Job.model_validate(
        {
            "id": row["id"], "status": status, "step": row["step"],
            "waiting_for": row["waiting_for"] if status == "awaiting_review" else None,
            "position": position, "mode": row["mode"], "objective": row["objective"] or "",
            "ai": row["ai_enabled"],
            "file": {
                "name": row["file_name"], "format": row["file_format"], "bytes": row["file_bytes"]
            },
            "rows": row["row_count"],
            "quality": {"before": row["quality_before"], "after": row["quality_after"]},
            "error": error, "reruns": row["reruns"],
            "created_at": row["created_at"], "finished_at": row["finished_at"],
            "expires_at": row["expires_at"],
        }
    )  # fmt: skip


@router.get("", summary="Lister vos analyses")
def list_jobs(
    client: Anyone,
    shared: Shared,
    size: Annotated[int, Query(alias="limit", ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
) -> JobPage:
    """Les plus récentes d'abord."""
    after = _read_cursor(cursor) if cursor else (None, None)
    with shared.database.client(client.id) as db:
        rows = db.execute(
            COLUMNS + " WHERE client_id = %(client)s AND (%(at)s::timestamptz IS NULL"
            " OR (created_at, id) < (%(at)s::timestamptz, %(id)s::uuid))"
            " ORDER BY created_at DESC, id DESC LIMIT %(size)s",
            {"client": client.id, "at": after[0], "id": after[1], "size": size + 1},
        ).fetchall()
    following = None
    if len(rows) > size:
        last = rows[size - 1]
        text = f"{last['created_at'].isoformat()}|{last['id']}"
        following = base64.urlsafe_b64encode(text.encode()).decode()
    return JobPage(items=[_view(None, row) for row in rows[:size]], next=following)


def _read_cursor(cursor: str) -> tuple[datetime, UUID]:
    try:
        at, id_ = base64.urlsafe_b64decode(cursor).decode().split("|")
        return datetime.fromisoformat(at).astimezone(UTC), UUID(id_)
    except ValueError, OverflowError:
        raise invalid("cursor", "Reprenez la valeur de `next` sans la modifier.") from None


@router.get("/{job_id}", summary="Suivre une analyse")
def get_job(job_id: UUID, client: Anyone, shared: Shared) -> Job:
    with shared.database.client(client.id) as db:
        row = _find(db, job_id)
    return _view(shared, row)


# --- Validation ---


def _check_state(row: dict[str, Any], ready: bool) -> None:
    if row["gone"]:
        raise ApiError(410, "expired", "Les fichiers de cette analyse ont été supprimés.")
    if not ready:
        raise ApiError(
            409,
            "wrong_state",
            f"Impossible dans l'état actuel : « {row['status']} »"
            + (f", en attente de « {row['waiting_for']} »." if row["waiting_for"] else "."),
        )


def _json_file(shared: Services, job: UUID, name: str) -> Response:
    return Response(read(shared.storage, job, name), media_type="application/json")


@router.get("/{job_id}/preview", summary="Aperçu du fichier et types détectés")
def get_preview(job_id: UUID, client: Anyone, shared: Shared) -> Response:
    """Si `waiting_for` vaut `sheet`, seule la liste `sheets` est présente. S'il vaut `assembly`,
    `assembly` décrit chaque fichier et les façons de les réunir."""
    with shared.database.client(client.id) as db:
        row = _find(db, job_id)
    _check_state(row, row["status"] in ("awaiting_review", "completed"))
    return _json_file(shared, job_id, "preview.json")


@router.get("/{job_id}/corrections", summary="Corrections proposées")
def get_corrections(job_id: UUID, client: Anyone, shared: Shared) -> Response:
    """Si `safe` vaut `true`, elle est appliquée d'office. Sinon, elle attend votre accord."""
    with shared.database.client(client.id) as db:
        row = _find(db, job_id)
    _check_state(row, row["status"] == "completed" or row["waiting_for"] == "corrections")
    return _json_file(shared, job_id, "corrections.json")


@router.post("/{job_id}/decisions", status_code=202, summary="Répondre à une validation")
def answer_job(
    job_id: UUID,
    answer: Annotated[
        Answer,
        Body(
            openapi_examples={
                "sheet": {"value": {"kind": "sheet", "sheet": "Ventes 2025"}},
                "types": {
                    "value": {
                        "kind": "types",
                        "columns": {"Code postal": "identifier"},
                        "sensitive": ["Téléphone"],
                    }
                },
                "corrections": {
                    "value": {
                        "kind": "corrections",
                        "corrections": {
                            "duplicates": {"accept": True},
                            "fill-3": {"accept": True, "method": "median"},
                        },
                    }
                },
            }
        ),
    ],
    client: Anyone,
    shared: Shared,
) -> Job:
    """La réponse doit correspondre à `waiting_for`. L'analyse reprend aussitôt."""
    with shared.database.client(client.id) as db:
        row = _find(db, job_id)
    _check_state(row, row["waiting_for"] == answer.kind)
    sheets = _check_answer(shared, job_id, answer)
    with shared.database.client(client.id) as db:
        db.execute("SELECT pg_advisory_xact_lock(7101)")
        _check_share(db, client)
        changed = db.execute(
            "UPDATE jobs SET status = 'queued', waiting_for = NULL, queued_at = now()"
            " WHERE id = %s AND status = 'awaiting_review' AND waiting_for = %s",
            [job_id, answer.kind],
        ).rowcount
        if not changed:  # une autre réponse est arrivée juste avant
            _check_state(_find(db, job_id), False)
        content = answer.model_dump(exclude={"kind", "remember"})
        if isinstance(answer, SheetAnswer):
            content = {"sheets": sheets} if answer.all else {"sheet": answer.sheet}
        if isinstance(answer, CorrectionsAnswer):
            content = content["corrections"]
        _add_review(db, job_id, answer.kind, content)
        row = _find(db, job_id)
    shared.dispatcher.wake()
    if isinstance(answer, TypesAnswer | CorrectionsAnswer) and answer.remember:
        try:  # l'analyse a déjà repris : ne pas retenir ces choix n'est pas une panne
            remember(shared, client.id, job_id, row["file_name"], answer)
        except Exception as error:
            log_failure(log, error, during="modele", job_id=str(job_id))
    return _view(shared, row)


def _check_answer(shared: Services, job: UUID, answer: Answer) -> list[str]:
    """Rien d'inconnu n'est accepté : feuille, colonne, correction ou méthode. Rend les feuilles."""
    if isinstance(answer, SheetAnswer):
        sheets: list[str] = json.loads(read(shared.storage, job, "preview.json"))["sheets"]
        if answer.all and len(sheets) > MAX_PARTS:
            raise invalid("all", f"{MAX_PARTS} feuilles au plus peuvent être réunies.")
        if not answer.all and answer.sheet not in sheets:
            raise invalid("sheet", f"Feuilles possibles : {', '.join(sheets)}.")
        return sheets
    if isinstance(answer, AssemblyAnswer):
        plan = json.loads(read(shared.storage, job, "preview.json"))["assembly"]
        if answer.mode == "stack" and not plan["stack"]:
            raise invalid("mode", "Ces tableaux n'ont aucune colonne du même nom.")
        known = [option["id"] for option in plan["join"]]
        if answer.mode == "join" and answer.option not in known:
            raise invalid("option", f"Croisements possibles : {', '.join(known) or 'aucun'}.")
    elif isinstance(answer, TypesAnswer):
        preview = json.loads(read(shared.storage, job, "preview.json"))
        columns = preview["columns"]
        types = {column["name"]: column["type"] for column in columns}
        for field, names in (("columns", answer.columns), ("sensitive", answer.sensitive or [])):
            for name in names:
                if name not in types:
                    raise invalid(f"{field}.{name[:100]}", "Cette colonne n'existe pas.")
        for name in answer.columns:
            if types[name] == "empty":
                raise invalid(f"columns.{name}", "Cette colonne est vide : elle n'a pas de type.")
        check_formulas(columns_of(preview, answer.columns), answer.computed)
    elif isinstance(answer, CorrectionsAnswer):
        _check_corrections(shared, job, answer.corrections)
    return []


def _check_corrections(shared: Services, job: UUID, answers: dict[str, CorrectionAnswer]) -> None:
    proposed = json.loads(read(shared.storage, job, "corrections.json"))["corrections"]
    questions = {c["id"]: {o["method"] for o in c["options"]} for c in proposed if not c["safe"]}
    for id_, given in answers.items():
        if id_ not in questions:
            raise invalid(f"corrections.{id_[:100]}", "Cette correction n'est pas à valider.")
        if given.method is not None and given.method not in questions[id_]:
            methods = ", ".join(sorted(questions[id_])) or "aucune"
            raise invalid(f"corrections.{id_}.method", f"Méthodes possibles : {methods}.")
    if absent := questions.keys() - answers.keys():
        raise invalid("corrections", f"Sans réponse : {', '.join(sorted(absent))}.")


# --- Relancer ---


@router.post("/{job_id}/rerun", status_code=202, summary="Refaire une analyse terminée")
def rerun_job(job_id: UUID, asked: Rerun, client: Anyone, shared: Shared) -> Job:
    """Avec d'autres réponses aux corrections, ou des colonnes calculées. Le fichier n'est pas
    renvoyé et le quota du jour ne bouge pas. Le nouveau résultat remplace l'ancien ; si la relance
    échoue, l'ancien reste."""
    row = completed(shared, client, job_id)
    _check_corrections(shared, job_id, asked.corrections)
    with shared.database.client(client.id) as db:
        known = db.execute(
            "SELECT answer FROM job_reviews WHERE job_id = %s AND kind = 'types'", [job_id]
        ).fetchone()
    types = {"columns": {}, "sensitive": None, **(known["answer"] if known else {})}
    preview = json.loads(read(shared.storage, job_id, "preview.json"))
    check_formulas(columns_of(preview, types["columns"]), asked.computed)
    types["computed"] = [one.model_dump() for one in asked.computed]
    with shared.database.client(client.id) as db:
        db.execute("SELECT pg_advisory_xact_lock(7101)")
        _check_share(db, client)
        # « attempts » repart de zéro : c'est un nouveau traitement, avec ses deux essais.
        changed = db.execute(
            "UPDATE jobs SET status = 'queued', mode = 'review', queued_at = now(), attempts = 0,"
            " reruns = reruns + 1 WHERE id = %s AND status = 'completed' AND reruns < %s",
            [job_id, MAX_RERUNS],
        ).rowcount
        if not changed:
            _check_state(_find(db, job_id), row["reruns"] >= MAX_RERUNS)
            message = f"Cette analyse a déjà été refaite {MAX_RERUNS} fois. Renvoyez le fichier."
            raise ApiError(409, "too_many_reruns", message)
        corrections = {id_: given.model_dump() for id_, given in asked.corrections.items()}
        for kind, content in (("types", types), ("corrections", corrections)):
            db.execute(
                "INSERT INTO job_reviews (job_id, kind, answer) VALUES (%s, %s, %s)"
                " ON CONFLICT (job_id, kind) DO UPDATE SET answer = EXCLUDED.answer,"
                " created_at = now()",
                [job_id, kind, json.dumps(content)],
            )
        row = _find(db, job_id)
    shared.dispatcher.wake()
    return _view(shared, row)


# --- Résultats ---


def completed(shared: Services, client: Client, job: UUID) -> dict[str, Any]:
    with shared.database.client(client.id) as db:
        row = _find(db, job)
    _check_state(row, row["status"] == "completed")
    return row


@router.get("/{job_id}/result", summary="Résultat complet")
def get_result(job_id: UUID, client: Anyone, shared: Shared) -> Response:
    """Décisions avec preuves et niveau de confiance, constats, qualité et journal."""
    completed(shared, client, job_id)
    return _json_file(shared, job_id, "result.json")


@router.get("/{job_id}/dashboard", summary="Tableau de bord, prêt à filtrer")
def get_dashboard(job_id: UUID, client: Anyone, shared: Shared) -> Response:
    """Sommes et effectifs par période et par catégorie, sans aucune ligne du fichier."""
    completed(shared, client, job_id)
    return _json_file(shared, job_id, "cube.json")


@router.post("/{job_id}/query", summary="Chiffres filtrés du tableau de bord")
def query_job(job_id: UUID, asked: DashboardQuery, client: Anyone, shared: Shared) -> QueryResult:
    completed(shared, client, job_id)
    cube = json.loads(read(shared.storage, job_id, "cube.json"))
    measures: dict[str, Any] = {"rows": {"role": "sum"}}
    measures |= {m["id"]: m for m in cube["measures"]}
    dimensions = {
        d["id"]: [v["label"] for v in d["values"]] + [None] for d in cube["dimensions"]
    }  # la dernière place est celle des cases vides
    if asked.measure not in measures:
        raise invalid("measure", f"Mesures possibles : {', '.join(measures)}.")
    if asked.by not in (None, "period", *dimensions):
        raise invalid("by", f"Possible : {', '.join(['period', *dimensions])}.")
    if asked.by == "period" and not cube["periods"]:
        raise invalid("by", "Ce fichier n'a pas de date utilisable.")
    filters = {}
    for name, values in asked.filters.items():
        if name not in dimensions:
            raise invalid(f"filters.{name[:50]}", f"Dimensions : {', '.join(dimensions)}.")
        if unknown := [v for v in values if v not in dimensions[name]]:
            raise invalid(f"filters.{name}", f"Valeur inconnue : {str(unknown[0])[:100]}.")
        filters[name] = {dimensions[name].index(v) for v in values}
    groups = aggregate(
        cube,
        asked.measure,
        "t" if asked.by == "period" else asked.by,
        filters,
        chosen_periods(cube["periods"], asked),
    )
    names = cube["periods"] if asked.by == "period" else dimensions.get(asked.by or "", [])
    role = measures[asked.measure]["role"]
    return QueryResult(
        measure=asked.measure,
        role=role,
        items=[
            QueryRow(
                key=None if place is None else names[place], rows=group[0], value=shown(role, group)
            )
            for place, group in sorted(groups.items(), key=lambda g: (g[0] is None, g[0] or 0))
        ],
    )


def chosen_periods(periods: list[str], asked: Selection) -> tuple[int, int] | None:
    if asked.start is None and asked.end is None:
        return None
    for field, value in (("start", asked.start), ("end", asked.end)):
        if value is not None and value not in periods:
            known = f"de {periods[0]} à {periods[-1]}" if periods else "aucune"
            raise invalid(field, f"Périodes : {known}, au début de chaque période.")
    first = periods.index(asked.start) if asked.start else 0
    last = periods.index(asked.end) if asked.end else len(periods) - 1
    return first, last


def _downloader(
    job_id: UUID,
    file_type: FileType,
    request: Request,
    shared: Shared,
    credentials: Annotated[Any, Depends(bearer)],
    token: Annotated[
        str | None, Query(max_length=100, description="Jeton de fichier, à la place d'une clé.")
    ] = None,
) -> Client:
    if token is None:
        return current_client(request, shared, credentials)
    client = use_file_token(shared, token, job_id, file_type)
    if client is None:
        raise unauthorized()
    limit(shared.per_client, str(client.id))
    return client


@router.get(
    "/{job_id}/files/{file_type}",
    summary="Télécharger un fichier",
    response_class=StreamingResponse,
)
def download(
    job_id: UUID,
    file_type: FileType,
    shared: Shared,
    client: Annotated[Client, Depends(_downloader)],
) -> StreamingResponse:
    """`csv` pour Excel en français, `parquet` pour les programmes, `pdf`,
    `pptx` pour PowerPoint et `journal`."""
    row = completed(shared, client, job_id)
    name, media_type = FILES[file_type]
    try:
        size, chunks = shared.storage.open(job_id, name)
    except Missing:
        if file_type != "pptx":
            raise not_found() from None
        size, chunks = _slides(shared.storage, job_id)
    base = re.sub(r"[^A-Za-z0-9_-]+", "-", Path(row["file_name"]).stem).strip("-")[:60]
    label = "-".join(filter(None, ("tamis", base, EXPORTS[name])))
    return StreamingResponse(
        _closing(chunks),
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{label}"',
            "Content-Length": str(size),
            # La compression retire la ligne du dessus ; le site garde celle-ci pour sa barre.
            "X-File-Size": str(size),
        },
    )


_drawing = threading.Lock()  # une présentation à la fois : le serveur a peu de mémoire


def _slides(storage: Storage, job: UUID) -> tuple[int, Iterator[bytes]]:
    """Une analyse d'avant le 26 décembre 2026 n'a pas de présentation. Son résultat est gardé :
    elle s'écrit au premier téléchargement, avec les mêmes chiffres."""
    from tamis_engine.slides import restore, write_slides  # lourd, et rarement utile ici

    with _drawing, tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "slides.pptx"
        result, cube = (
            json.loads(read(storage, job, name)) for name in ("result.json", "cube.json")
        )
        write_slides(path, restore(result), cube)
        storage.put(job, path.name, path)
    return storage.open(job, path.name)


def _closing(chunks: Iterator[bytes]) -> Iterator[bytes]:
    try:
        yield from chunks
    finally:
        if close := getattr(chunks, "close", None):
            close()


@router.delete("/{job_id}", status_code=204, summary="Supprimer une analyse et ses fichiers")
def delete_job(job_id: UUID, client: Anyone, shared: Shared) -> None:
    """Définitif, même si l'analyse est en cours. Le crédit du jour n'est pas rendu."""
    with shared.database.client(client.id) as db:
        _find(db, job_id)
    shared.dispatcher.cancel(job_id)
    shared.storage.delete(job_id)
    with shared.database.client(client.id) as db:
        db.execute("DELETE FROM jobs WHERE id = %s", [job_id])
    shared.dispatcher.wake()
