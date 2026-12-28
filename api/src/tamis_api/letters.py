"""Les e-mails sur ses propres analyses. L'API les décide ; le serveur du site les envoie.

Railway n'ouvre pas de liaison vers une boîte mail : l'API appelle donc le site, qui a la boîte.
L'e-mail ne dit rien du fichier, pas même son nom : il traverse une messagerie extérieure.
"""

import json
import logging
import urllib.error
import urllib.request
from threading import Lock, Thread
from typing import Any
from uuid import UUID

from tamis_api.config import Settings
from tamis_api.database import Connection, Database
from tamis_api.logs import log_failure, write

log = logging.getLogger("tamis")
TRIES = 3
PER_DAY = 150  # la boîte gratuite envoie aussi les codes de connexion et les annonces
PER_TURN = 20
CLAIM = (
    "UPDATE letters l SET tries = l.tries + 1 FROM clients c WHERE l.id = (SELECT w.id"
    " FROM letters w JOIN clients k ON k.id = w.client_id WHERE w.sent_at IS NULL"
    " AND w.tries < %s AND w.created_at > now() - interval '2 days' AND NOT w.id = ANY(%s)"
    " AND k.mail_jobs AND k.revoked_at IS NULL"
    " ORDER BY w.id LIMIT 1 FOR UPDATE OF w SKIP LOCKED) AND c.id = l.client_id"
    " RETURNING l.id, l.kind, l.job_id, l.count, l.due, c.email"
)


def post_letter(
    db: Connection, client: UUID, kind: str, *, job: UUID | None = None, count: int | None = None,
    due: Any = None,
) -> None:  # fmt: skip
    """Rien n'est écrit sans l'accord de la personne."""
    db.execute(
        "INSERT INTO letters (client_id, kind, job_id, count, due)"
        " SELECT id, %s, %s, %s, %s FROM clients"
        " WHERE id = %s AND mail_jobs AND email IS NOT NULL AND revoked_at IS NULL",
        [kind, job, count, due, client],
    )


class Postman:
    def __init__(self, settings: Settings, database: Database) -> None:
        self._url = settings.mail_url
        self._secret = settings.relay_secret
        self._database = database
        self._one = Lock()

    def wake(self) -> None:
        """Sans attendre : le répartiteur passe à l'analyse suivante."""
        if self._url:
            Thread(target=self._quietly, name="facteur", daemon=True).start()

    def _quietly(self) -> None:
        try:
            self.deliver()
        except Exception as error:  # la tâche de la nuit réessaiera
            log_failure(log, error, during="courrier")

    def deliver(self) -> int:
        """Envoie ce qui attend. Une lettre refusée reste, pour trois essais en tout."""
        if not self._url or not self._one.acquire(blocking=False):
            return 0
        sent, seen = 0, list[int]()
        try:
            while len(seen) < PER_TURN:
                with self._database.system() as db:
                    today = db.execute(
                        "SELECT count(*) AS n FROM letters WHERE sent_at > now() - interval '1 day'"
                    ).fetchall()[0]["n"]
                    row = None if today >= PER_DAY else db.execute(CLAIM, [TRIES, seen]).fetchone()
                if row is None:
                    break
                seen.append(row["id"])
                if self._send(row):
                    sent += 1
                    with self._database.system() as db:
                        db.execute("UPDATE letters SET sent_at = now() WHERE id = %s", [row["id"]])
        finally:
            self._one.release()
        if seen:
            write(log, "courrier", envoyes=sent, rates=len(seen) - sent)
        return sent

    def _send(self, row: dict[str, Any]) -> bool:
        content = {
            "kind": row["kind"],
            "email": row["email"],
            "job": str(row["job_id"]) if row["job_id"] else None,
            "count": row["count"],
            "due": row["due"].isoformat() if row["due"] else None,
        }
        request = urllib.request.Request(  # noqa: S310
            self._url,
            data=json.dumps(content).encode(),
            headers={"Content-Type": "application/json", "X-Relay-Secret": self._secret},
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as answer:  # noqa: S310
                return bool(answer.status == 202)
        except urllib.error.HTTPError as error:
            write(log, "courrier refusé", status=error.code)
        except OSError:
            write(log, "courrier impossible")
        return False
