import asyncio
import hashlib
import json
import os
import secrets
import sys
import tempfile
import time
from collections import deque
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

MAX_BYTES = 10 * 1024 * 1024
STARTED = time.time()
TOKEN = os.environ["PROTO_TOKEN"]
one_at_a_time = asyncio.Lock()

# Essai public : le navigateur envoie un fichier fictif connu d'avance, et rien d'autre.
ESSAI_SHA256 = "143379b6db45fc90b0d31e7bff9a67b585761de0d8b0a597a19a2d83c8f2802b"
ESSAIS_PAR_HEURE = 60
jetons: dict[str, float] = {}
PAR_VISITEUR = 20  # une classe derrière la même box partage une seule adresse
emissions: deque[tuple[float, str]] = deque()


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


@app.post("/essai/jeton", dependencies=[Depends(check_token)])
async def creer_jeton(x_visitor_ip: Annotated[str, Header()] = "inconnue") -> dict[str, str]:
    now = time.monotonic()
    while emissions and emissions[0][0] < now - 3600:
        emissions.popleft()
    siens = sum(visiteur == x_visitor_ip for _, visiteur in emissions)
    if len(emissions) >= ESSAIS_PAR_HEURE or siens >= PAR_VISITEUR:
        raise HTTPException(429, "Trop d'essais cette heure-ci.")
    for old in [j for j, fin in jetons.items() if fin < now]:
        del jetons[old]
    emissions.append((now, x_visitor_ip))
    jeton = secrets.token_urlsafe(32)
    jetons[jeton] = now + 300
    return {"jeton": jeton}


@app.post("/essai")
async def essai(
    request: Request, authorization: Annotated[str, Header()] = ""
) -> dict[str, object]:
    if jetons.pop(authorization.removeprefix("Bearer "), 0) < time.monotonic():
        raise HTTPException(401, "Autorisation d'envoi expirée ou déjà utilisée.")
    result = await traiter(request)
    return {k: result[k] for k in ("lignes", "doublons", "envoi_s", "traitement_s")}


async def traiter(request: Request) -> dict[str, object]:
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
            if digest.hexdigest() != ESSAI_SHA256:
                raise HTTPException(422, "Seul le fichier de l'essai est accepté.")
            received = time.perf_counter()
            process = await asyncio.create_subprocess_exec(
                sys.executable, "traitement.py", folder, stdout=asyncio.subprocess.PIPE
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
                "envoi_s": round(received - start, 1),
                "traitement_s": round(time.perf_counter() - received, 1),
                **json.loads(output),
            }
