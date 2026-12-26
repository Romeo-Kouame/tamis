"""Erreurs survenues dans le navigateur des visiteurs : le propriétaire est prévenu, sans savoir
chez qui."""

import hashlib
import re
from uuid import UUID

from fastapi import APIRouter, Request

from tamis_api.access import Owner, RelayOnly, Shared, address, limit
from tamis_api.errors import not_found
from tamis_api.schemas import BrowserError, SeenError

MAX_ERRORS = 200  # différentes : au-delà, c'est un abus
router = APIRouter(prefix="/browser-errors")
QUOTED = re.compile(r"\"[^\"]*\"|'[^']*'|`[^`]*`|«[^»]*»|“[^”]*”")
NAME = re.compile(r"[A-Za-z_$][\w$.-]{0,40}")
PERSONAL = re.compile(r"https?://\S+|\S+@\S+|\d[\d .,:/-]{3,}\d")


def mask(message: str) -> str:
    """Garde ce qui décrit la panne. Un texte cité ou un long nombre peut venir d'un fichier."""

    def quoted(found: re.Match[str]) -> str:
        text = found[0]
        return text if NAME.fullmatch(text[1:-1]) else f"{text[0]}…{text[-1]}"

    return " ".join(PERSONAL.sub("…", QUOTED.sub(quoted, message)).split())[:300]


@router.post("", status_code=202, include_in_schema=False, dependencies=[RelayOnly])
def report(sent: BrowserError, request: Request, shared: Shared) -> None:
    limit(shared.browser_errors, address(request, shared.settings))
    if not (message := mask(sent.message)):
        return
    fingerprint = hashlib.sha256("\0".join((message, sent.place, sent.page)).encode()).digest()
    with shared.database.system() as db:
        db.execute(
            "INSERT INTO browser_errors AS e (fingerprint, message, place, page, browser)"
            " SELECT %(print)s, %(message)s, %(place)s, %(page)s, %(browser)s"
            " WHERE (SELECT count(*) FROM browser_errors) < %(max)s"
            "  OR EXISTS (SELECT 1 FROM browser_errors WHERE fingerprint = %(print)s)"
            " ON CONFLICT (fingerprint) DO UPDATE SET"
            "  times = e.times + 1, last_seen = now(), browser = excluded.browser",
            {"print": fingerprint, "message": message, "place": sent.place, "page": sent.page,
             "browser": sent.browser, "max": MAX_ERRORS},
        )  # fmt: skip


@router.get("", tags=["Propriétaire"], summary="Lister les erreurs vues par les visiteurs")
def list_errors(owner: Owner, shared: Shared) -> list[SeenError]:
    with shared.database.client(owner.id) as db:
        rows = db.execute(
            "SELECT id, message, place, page, browser, times, first_seen, last_seen"
            " FROM browser_errors ORDER BY last_seen DESC"
        ).fetchall()
    return [SeenError(**row) for row in rows]


@router.delete("/{error_id}", status_code=204, tags=["Propriétaire"], summary="Effacer une erreur")
def delete_error(error_id: UUID, owner: Owner, shared: Shared) -> None:
    """Si elle revient, elle comptera comme nouvelle."""
    with shared.database.client(owner.id) as db:
        if not db.execute("DELETE FROM browser_errors WHERE id = %s", [error_id]).rowcount:
            raise not_found()
