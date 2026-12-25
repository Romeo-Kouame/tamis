import asyncio
import hashlib
import json
import os
import resource
import secrets
import sys
import tempfile
import time
from collections import deque
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

MAX_BYTES = 10 * 1024 * 1024
STARTED = time.time()
TOKEN = os.environ["PROTO_TOKEN"]
one_at_a_time = asyncio.Lock()

# Essai public : le navigateur envoie un fichier fictif connu d'avance, et rien d'autre.
ESSAI_SHA256 = "143379b6db45fc90b0d31e7bff9a67b585761de0d8b0a597a19a2d83c8f2802b"
ESSAIS_PAR_HEURE = 12
jetons: dict[str, float] = {}
emissions: deque[float] = deque()


def check_token(authorization: Annotated[str, Header()] = "") -> None:
    if not secrets.compare_digest(authorization.encode(), f"Bearer {TOKEN}".encode()):
        raise HTTPException(401, "Clé invalide.")


app = FastAPI(title="Tamis, prototype", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.environ.get("WEB_ORIGIN", "http://localhost:3000")],
    allow_methods=["POST"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health")
def health() -> dict[str, object]:
    return {"status": "ok", "allume_depuis_s": round(time.time() - STARTED)}


@app.post("/analyse", dependencies=[Depends(check_token)])
async def analyse(request: Request, format: Literal["csv", "xlsx"]) -> dict[str, object]:
    return await traiter(request, format)


@app.post("/essai/jeton", dependencies=[Depends(check_token)])
async def creer_jeton() -> dict[str, str]:
    now = time.monotonic()
    while emissions and emissions[0] < now - 3600:
        emissions.popleft()
    if len(emissions) >= ESSAIS_PAR_HEURE:
        raise HTTPException(429, "Trop d'essais cette heure-ci.")
    for old in [j for j, fin in jetons.items() if fin < now]:
        del jetons[old]
    emissions.append(now)
    jeton = secrets.token_urlsafe(32)
    jetons[jeton] = now + 300
    return {"jeton": jeton}


@app.post("/essai")
async def essai(
    request: Request, authorization: Annotated[str, Header()] = ""
) -> dict[str, object]:
    if jetons.pop(authorization.removeprefix("Bearer "), 0) < time.monotonic():
        raise HTTPException(401, "Autorisation d'envoi expirée ou déjà utilisée.")
    result = await traiter(request, "csv", ESSAI_SHA256)
    return {k: result[k] for k in ("lignes", "doublons", "envoi_s", "traitement_s")}


async def traiter(request: Request, format: str, sha256: str = "") -> dict[str, object]:
    if one_at_a_time.locked():
        raise HTTPException(429, "Une analyse est déjà en cours.")
    async with one_at_a_time:
        with tempfile.TemporaryDirectory() as folder:
            start, size = time.perf_counter(), 0
            digest = hashlib.sha256()
            try:
                async with asyncio.timeout(240):
                    with (Path(folder) / "source").open("wb") as file:
                        async for chunk in request.stream():
                            size += len(chunk)
                            if size > MAX_BYTES:
                                raise HTTPException(413, "Ce fichier dépasse 10 Mo.")
                            digest.update(chunk)
                            file.write(chunk)
            except TimeoutError:
                raise HTTPException(408, "Envoi trop long.") from None
            if sha256 and digest.hexdigest() != sha256:
                raise HTTPException(422, "Seul le fichier de l'essai est accepté.")
            received = time.perf_counter()
            process = await asyncio.create_subprocess_exec(
                sys.executable, "traitement.py", folder, format, stdout=asyncio.subprocess.PIPE
            )
            try:
                output, _ = await asyncio.wait_for(process.communicate(), timeout=240)
            except TimeoutError:
                process.kill()
                await process.wait()
                raise HTTPException(504, "Traitement trop long.") from None
            if process.returncode:
                raise HTTPException(500, f"Traitement arrêté (code {process.returncode}).")
            return {
                "taille_mo": round(size / 1e6, 1),
                "envoi_s": round(received - start, 1),
                "traitement_s": round(time.perf_counter() - received, 1),
                "api_ram_max_mo": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1000),
                "conteneur": container_memory(),
                **json.loads(output),
            }


def container_memory() -> dict[str, str]:
    """Le pic du conteneur compte aussi le cache de fichiers, que Linux libère au besoin."""
    values = {}
    for name in ("memory.max", "memory.peak", "memory.events"):
        try:
            values[name] = (Path("/sys/fs/cgroup") / name).read_text().strip().replace("\n", ", ")
        except OSError:
            values[name] = "inconnu"
    return values


@app.get("/base", dependencies=[Depends(check_token)])
def base() -> dict[str, object]:
    import psycopg

    start = time.perf_counter()
    with psycopg.connect(os.environ["DATABASE_URL_API"], connect_timeout=20) as db:
        connected = time.perf_counter()
        row = db.execute(
            "SELECT current_user, current_setting('server_version'), (SELECT count(*) FROM jobs)"
        ).fetchall()[0]
    return {
        "role": row[0],
        "version": row[1],
        "taches_visibles_sans_identite": row[2],
        "connexion_s": round(connected - start, 2),
        "requete_s": round(time.perf_counter() - connected, 2),
    }


@app.get("/stockage", dependencies=[Depends(check_token)])
def stockage() -> dict[str, object]:
    import boto3
    from botocore.config import Config

    s3 = boto3.client(
        "s3",
        endpoint_url=os.environ["S3_ENDPOINT"],
        aws_access_key_id=os.environ["S3_ACCESS_KEY"],
        aws_secret_access_key=os.environ["S3_SECRET_KEY"],
        region_name="auto",
        config=Config(s3={"addressing_style": "virtual"}),
    )
    target = {"Bucket": os.environ["S3_BUCKET"], "Key": f"prototype/{secrets.token_hex(8)}"}
    content, start = os.urandom(5_000_000), time.perf_counter()
    s3.put_object(**target, Body=content)
    same = s3.get_object(**target)["Body"].read() == content
    s3.delete_object(**target)
    left = s3.list_objects_v2(Bucket=target["Bucket"], Prefix=target["Key"])["KeyCount"]
    return {
        "contenu_identique": same,
        "efface": left == 0,
        "duree_s": round(time.perf_counter() - start, 1),
    }
