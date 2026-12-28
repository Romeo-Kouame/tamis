"""Répartiteur : prend les tâches une par une et lance leur traitement dans un processus séparé.

Il dort jusqu'à ce que l'API le réveille. Interroger la base en boucle empêcherait la mise en
veille de Railway et de Neon.
"""

import contextlib
import ctypes
import json
import logging
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from threading import Event, Lock, Thread, Timer
from typing import Any
from uuid import UUID

from tamis_engine.export_names import EXPORTS

from tamis_api.assistant import Assistant
from tamis_api.config import Settings
from tamis_api.database import Connection, Database
from tamis_api.explain import Question
from tamis_api.letters import Postman, post_letter
from tamis_api.logs import log_failure, write
from tamis_api.storage import Missing, Storage

log = logging.getLogger("tamis")

# Gardés pendant les pauses de validation, pour reprendre sans tout refaire.
WORKING = ("import.json", "raw.parquet", "preview.json", "corrections.json")
SOURCES = "sources.json"  # noms des fichiers, quand il y en a plusieurs
RESULTS = ("clean.parquet", "changes.parquet", "tracks.json", "rows.parquet", *EXPORTS)
STEPS = {"import", "diagnose", "propose", "clean", "analyze", "decide", "export"}
RETRIES = 5
MESSAGES = {
    "timeout": "L'analyse a dépassé le temps autorisé. Réduisez le fichier, puis réessayez.",
    "interrupted": "Le serveur s'est arrêté deux fois pendant l'analyse. Renvoyez le fichier.",
    "internal": "L'analyse s'est arrêtée à cause d'une erreur de notre côté.",
}


class Dispatcher:
    def __init__(
        self,
        settings: Settings,
        database: Database,
        storage: Storage,
        assistant: Assistant | None = None,
    ) -> None:
        self._seconds = settings.job_seconds
        self._database = database
        self._storage = storage
        self._assistant = assistant
        self.postman = Postman(settings, database)
        self._wake = Event()
        self._stopping = False
        self._thread: Thread | None = None
        self._lock = Lock()
        self._saving = Lock()
        self._current: tuple[UUID, subprocess.Popen[str]] | None = None
        self._cancelled: set[UUID] = set()

    # --- Vie du répartiteur ---

    def start(self) -> None:
        _hide_memory()
        self._thread = Thread(target=self._loop, name="repartiteur", daemon=True)
        self._thread.start()
        self.wake()

    def wake(self) -> None:
        self._wake.set()

    def stop(self) -> None:
        """La tâche en cours est abandonnée ; elle sera reprise au prochain démarrage."""
        self._stopping = True
        self._kill()
        self.wake()
        if self._thread:
            self._thread.join(timeout=10)

    def cancel(self, job: UUID) -> None:
        """Arrête la tâche et interdit d'écrire encore ses fichiers."""
        with self._lock:
            self._cancelled.add(job)
        self._kill(job)
        with self._saving:  # laisse finir un enregistrement déjà commencé
            pass

    def _kill(self, job: UUID | None = None) -> None:
        with self._lock:
            if self._current and job in (None, self._current[0]):
                self._current[1].kill()

    def _loop(self) -> None:
        failures = 0
        while not self._stopping:
            # Après une panne de la base ou du stockage : quelques nouveaux essais, puis attente.
            self._wake.wait(timeout=5 * 2**failures if 0 < failures <= RETRIES else None)
            self._wake.clear()
            try:
                self.run_pending()
                failures = 0
            except Exception as error:
                failures += 1
                log_failure(log, error, during="repartiteur")

    # --- Traitement ---

    def run_pending(self) -> None:
        """Reprend les tâches interrompues, puis vide la file."""
        with self._database.system() as db:
            # Une relance interrompue rend le résultat précédent, toujours enregistré.
            db.execute(
                "UPDATE jobs SET status = CASE WHEN reruns > 0 THEN 'completed' ELSE 'failed'"
                " END::job_status, error_code = 'interrupted', finished_at = now()"
                " WHERE status = 'running' AND attempts >= 2"
            )
            db.execute("UPDATE jobs SET status = 'queued' WHERE status = 'running'")
        while not self._stopping and (job := self._claim()):
            self._process(job)

    def _claim(self) -> dict[str, Any] | None:
        with self._database.system() as db:
            return db.execute(
                "UPDATE jobs SET status = 'running', attempts = attempts + 1,"
                " started_at = coalesce(started_at, now())"
                " WHERE id = (SELECT id FROM jobs WHERE status = 'queued'"
                "   AND (expires_at IS NULL OR expires_at > now())"
                "   ORDER BY queued_at FOR UPDATE SKIP LOCKED LIMIT 1)"
                " RETURNING id, attempts, reruns, mode, objective, ai_enabled, file_name,"
                " (SELECT coalesce(jsonb_object_agg(kind, answer), '{}') FROM job_reviews"
                "  WHERE job_id = jobs.id) AS reviews"
            ).fetchone()

    def _process(self, job: dict[str, Any]) -> None:
        started = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="tamis-", ignore_cleanup_errors=True) as root:
            folder = Path(root) / str(job["id"])
            folder.mkdir()
            try:
                self._storage.fetch(job["id"], "source", folder / "source")
                names = self._fetch_others(job["id"], folder)
            except Missing:
                outcome: dict[str, Any] = {"error": {"code": "internal"}}
            else:
                self._prepare_folder(job, folder, names)
                outcome = self._run(job, folder)
            with self._saving:
                if self._stopping or job["id"] in self._cancelled:
                    return
                self._save(job, folder, outcome)
        write(
            log, "tache", job_id=str(job["id"]), ms=round((time.monotonic() - started) * 1000),
            waiting_for=outcome.get("waiting_for"), error=outcome.get("error", {}).get("code"),
        )  # fmt: skip

    def _fetch_others(self, job: UUID, folder: Path) -> list[str]:
        """Les autres fichiers d'une même analyse, et tous leurs noms. Vide s'il n'y en a qu'un."""
        try:
            self._storage.fetch(job, SOURCES, folder / SOURCES)
        except Missing:
            return []
        names: list[str] = json.loads((folder / SOURCES).read_text(encoding="utf-8"))
        for i in range(1, len(names)):
            self._storage.fetch(job, f"source-{i}", folder / f"source-{i}")
        return names

    def _prepare_folder(self, job: dict[str, Any], folder: Path, names: list[str]) -> None:
        reviews = job["reviews"]
        task = {
            "name": job["file_name"],
            "objective": job["objective"] or "",
            "mode": job["mode"],
            "ai": job["ai_enabled"] and self._assistant is not None,
            "names": names,
            "sheet": reviews.get("sheet", {}).get("sheet"),
            "sheets": reviews.get("sheet", {}).get("sheets"),
            "assembly": reviews.get("assembly"),
            "types": reviews.get("types"),
            "corrections": reviews.get("corrections"),
        }
        (folder / "task.json").write_text(json.dumps(task), encoding="utf-8")
        for name in WORKING:
            try:
                self._storage.fetch(job["id"], name, folder / name)
            except Missing:
                (folder / name).unlink(missing_ok=True)

    def _run(self, job: dict[str, Any], folder: Path) -> dict[str, Any]:
        with self._lock:
            if self._stopping or job["id"] in self._cancelled:
                return {}
            process = subprocess.Popen(  # noqa: S603
                [sys.executable, "-m", "tamis_api.process", str(folder)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                env=harmless_environment(),
            )
            self._current = (job["id"], process)
        late = Event()

        def expire() -> None:
            late.set()
            process.kill()

        timer = Timer(self._seconds, expire)
        timer.start()
        try:
            assert process.stdout and process.stdin  # noqa: S101
            asked = False
            for line in process.stdout:
                word, _, step = line.strip().partition(" ")
                if word == "step" and step in STEPS:
                    self._note_step(job, step)
                elif word == "ask" and not asked:  # une seule question par analyse
                    asked = True
                    reply = "answered" if self._ask(job, folder) else "nothing"
                    with contextlib.suppress(OSError):  # arrêté entre-temps
                        process.stdin.write(reply + "\n")
                        process.stdin.flush()
                else:
                    print(line, end="", flush=True)  # journal du processus
            code = process.wait()
        finally:
            timer.cancel()
            with self._lock:
                self._current = None
            if process.poll() is None:
                process.kill()
            process.wait()
            for pipe in (process.stdin, process.stdout):
                with contextlib.suppress(OSError):
                    if pipe:
                        pipe.close()
        if late.is_set():
            return {"error": {"code": "timeout"}}
        if code or not (folder / "outcome.json").exists():
            write(log, "processus arrêté", job_id=str(job["id"]), code=code)
            return {"error": {"code": "internal"}}
        outcome: dict[str, Any] = json.loads((folder / "outcome.json").read_text(encoding="utf-8"))
        return outcome

    def _ask(self, job: dict[str, Any], folder: Path) -> bool:
        if not (self._assistant and job["ai_enabled"]):
            return False
        try:
            question = Question(**json.loads((folder / "question.json").read_text("utf-8")))
            answer = self._assistant.ask(question, str(job["id"]))
        except Exception as error:  # base coupée, question illisible : textes standards
            log_failure(log, error, job_id=str(job["id"]), during="ia")
            return False
        if answer is None:
            return False
        (folder / "answer.json").write_text(json.dumps(answer), encoding="utf-8")
        return True

    def _note_step(self, job: dict[str, Any], step: str) -> None:
        with self._database.system() as db:
            db.execute(
                "UPDATE jobs SET step = %s WHERE id = %s AND status = 'running' AND attempts = %s",
                [step, job["id"], job["attempts"]],
            )

    def _save(self, job: dict[str, Any], folder: Path, outcome: dict[str, Any]) -> None:
        error, waiting = outcome.get("error"), outcome.get("waiting_for")
        if error:
            error.setdefault("message", MESSAGES.get(error["code"], MESSAGES["internal"]))
            (folder / "error.json").write_text(json.dumps(error), encoding="utf-8")
            names: tuple[str, ...] = ("error.json",)
        else:
            names = WORKING if waiting else WORKING + RESULTS
        for name in names:
            if (folder / name).exists():
                self._storage.put(job["id"], name, folder / name)
        status = "failed" if error else "awaiting_review" if waiting else "completed"
        if error and job["reruns"]:
            self._give_back(job, error["code"])
            return
        with self._database.system() as db:
            # « attempts » évite qu'un ancien serveur écrase le travail de celui qui l'a remplacé.
            saved = db.execute(
                "UPDATE jobs SET status = %(status)s, waiting_for = %(waiting)s,"
                " error_code = %(error)s, row_count = coalesce(%(rows)s, row_count),"
                " quality_before = coalesce(%(before)s, quality_before), quality_after = %(after)s,"
                " engine_version = coalesce(%(engine)s, engine_version),"
                " attempts = CASE WHEN %(waiting)s::review_kind IS NULL THEN attempts ELSE 0 END,"
                " finished_at = CASE WHEN %(waiting)s::review_kind IS NULL THEN now() END"
                " WHERE id = %(id)s AND status = 'running' AND attempts = %(attempts)s",
                {
                    "status": status, "waiting": waiting, "error": error and error["code"],
                    "rows": outcome.get("rows"), "before": outcome.get("quality_before"),
                    "after": outcome.get("quality_after"), "engine": outcome.get("engine_version"),
                    "id": job["id"], "attempts": job["attempts"],
                },
            ).rowcount  # fmt: skip
            if saved and not waiting and not job["reruns"]:
                self._announce(db, job["id"], "failed" if error else "ready")
            gone = (
                not saved
                and not db.execute("SELECT 1 FROM jobs WHERE id = %s", [job["id"]]).fetchone()
            )
        if saved and not waiting:
            self.postman.wake()
        if gone:  # supprimée pendant l'enregistrement
            self._storage.delete(job["id"])

    def _announce(self, db: Connection, job: UUID, kind: str) -> None:
        """Un e-mail à qui l'a demandé. Une analyse planifiée laisse aussi un avis dans l'espace."""
        row = db.execute("SELECT client_id, schedule_id FROM jobs WHERE id = %s", [job]).fetchone()
        if row is None:
            return
        post_letter(db, row["client_id"], kind, job=job)
        if row["schedule_id"] and kind == "ready":
            db.execute(
                "INSERT INTO notices (client_id, kind, job_id) VALUES (%s, 'ready', %s)",
                [row["client_id"], job],
            )

    def _give_back(self, job: dict[str, Any], code: str) -> None:
        """Une relance échouée ne coûte pas le résultat précédent : ses fichiers sont intacts."""
        with self._database.system() as db:
            db.execute(
                "UPDATE jobs SET status = 'completed', error_code = %s, finished_at = now()"
                " WHERE id = %s AND status = 'running' AND attempts = %s",
                [code, job["id"], job["attempts"]],
            )


def _hide_memory() -> None:
    """Sous Linux, un processus du même compte pourrait lire les secrets de celui-ci dans /proc.

    Le traitement d'un fichier piégé tourne sous ce compte : il ne doit pas y avoir accès.
    """
    if sys.platform == "linux":
        ctypes.CDLL(None, use_errno=True).prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE


def harmless_environment() -> dict[str, str]:
    """Le minimum pour lancer Python : ni adresse de base, ni clé."""
    kept = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "HOME", "LANG", "VIRTUAL_ENV")
    return {k: v for k, v in os.environ.items() if k.upper() in kept} | {"PYTHONUTF8": "1"}
