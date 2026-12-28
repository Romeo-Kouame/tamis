"""E-mails sur ses analyses, avis dans l'espace, et analyses relancées chaque semaine."""

import json
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from typing import Any

import psycopg
import pytest
from helpers import RELAY, Tamis
from tamis_api.errors import ApiError
from tamis_api.links import Fetched
from tamis_api.schedules import _next
from test_entry import post
from test_members import MAIL, error, join

TOKEN = "jeton-de-maintenance"  # noqa: S105
NIGHT = {"Authorization": f"Bearer {TOKEN}"}
SHEET = "https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit#gid=7"


class Site(HTTPServer):
    """Le serveur du site, réduit à sa route d'envoi."""

    received: list[dict[str, Any]]
    answer: int


@pytest.fixture
def site() -> Iterator[Site]:
    class Route(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            assert self.headers["X-Relay-Secret"] == RELAY["X-Relay-Secret"]
            size = int(self.headers["Content-Length"])
            server.received.append(json.loads(self.rfile.read(size)))
            self.send_response(server.answer)
            self.end_headers()

        def log_message(self, *_: Any) -> None:
            pass

    server = Site(("127.0.0.1", 0), Route)
    server.received, server.answer = [], 202
    Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def tamis(start: Callable[..., Tamis], site: Site) -> Tamis:
    url = f"http://127.0.0.1:{site.server_port}/api/courrier"
    return start(maintenance_token=TOKEN, mail_url=url)


@pytest.fixture
def by_hand(monkeypatch: pytest.MonkeyPatch) -> None:
    """Le facteur passe quand le test le demande."""
    monkeypatch.setattr("tamis_api.letters.Postman.wake", lambda _: None)


pytestmark = pytest.mark.usefixtures("by_hand")


def notices(tamis: Tamis, who: dict[str, str]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = tamis.http.get("/v1/notices", headers=who).json()
    return found


def test_no_mail_without_agreement(tamis: Tamis, site: Site, sales: bytes) -> None:
    awa = join(tamis)
    assert tamis.http.get("/v1/entry", headers=awa).json()["mail_jobs"] is False
    tamis.send(awa, sales, mode="auto")
    tamis.work()
    assert tamis.sql("SELECT count(*) FROM letters") == [(0,)]
    assert post(tamis, "notices/mail", awa, jobs=True).status_code == 204
    # Un réglage ne touche pas à l'autre.
    entry = tamis.http.get("/v1/entry", headers=awa).json()
    assert (entry["mail_jobs"], entry["mail_notices"]) == (True, True)
    job = tamis.send(awa, sales, mode="auto", name="paie-secrete.csv").json()["id"]
    tamis.work()
    assert tamis.dispatcher.postman.deliver() == 1
    # Ni nom de fichier, ni chiffre : l'e-mail traverse une messagerie extérieure.
    assert site.received == [
        {"kind": "ready", "email": MAIL, "job": job, "count": None, "due": None}
    ]
    assert tamis.dispatcher.postman.deliver() == 0  # jamais deux fois


def test_a_pause_or_a_rerun_writes_nothing(tamis: Tamis, sales: bytes) -> None:
    awa = join(tamis)
    post(tamis, "notices/mail", awa, jobs=True)
    tamis.send(awa, sales)
    tamis.work()
    assert tamis.sql("SELECT count(*) FROM letters") == [(0,)]


def test_a_letter_is_tried_three_times(tamis: Tamis, site: Site, sales: bytes) -> None:
    awa = join(tamis)
    post(tamis, "notices/mail", awa, jobs=True)
    tamis.send(awa, sales, mode="auto")
    tamis.work()
    site.answer = 502
    for _ in range(5):
        assert tamis.dispatcher.postman.deliver() == 0
    assert len(site.received) == 3
    # Un accord retiré entre-temps compte : rien ne part.
    site.answer = 202
    tamis.sql("UPDATE letters SET tries = 0")
    post(tamis, "notices/mail", awa, jobs=False)
    assert tamis.dispatcher.postman.deliver() == 0


def test_a_reminder_comes_before_the_files_go(tamis: Tamis, site: Site, sales: bytes) -> None:
    awa, key = join(tamis), tamis.key()
    post(tamis, "notices/mail", awa, jobs=True)
    for _ in range(2):
        tamis.send(awa, sales, mode="auto")
    tamis.send(key, sales, mode="auto")
    tamis.work()
    tamis.sql("DELETE FROM letters")
    purge = "/v1/maintenance/purge"
    tamis.http.post(purge, headers=NIGHT)
    assert notices(tamis, awa) == []  # encore six jours
    tamis.sql("UPDATE jobs SET expires_at = now() + interval '30 hours'")
    for _ in range(2):  # une seule fois, même si la tâche de la nuit est relancée
        assert tamis.http.post(purge, headers=NIGHT).status_code == 200
    [notice] = notices(tamis, awa)
    assert (notice["kind"], notice["after"], notice["read"]) == ("expiry", 2, False)
    assert [(sent["kind"], sent["count"]) for sent in site.received] == [("expiry", 2)]
    due = datetime.fromisoformat(site.received[0]["due"])
    assert 0 < (due - datetime.now(UTC)).total_seconds() < 48 * 3600


# --- Chaque semaine ---


def plan(tamis: Tamis, who: dict[str, str], **changes: Any) -> Any:
    asked = {
        "name": "Ventes", "url": SHEET, "objective": "Où vend-on le plus ?", "ai": False,
        "weekday": 1, "consent": True,
    }  # fmt: skip
    return post(tamis, "schedules", who, **(asked | changes))


@pytest.fixture
def google(monkeypatch: pytest.MonkeyPatch, sales: bytes) -> list[Any]:
    """Ce que Google rend, à changer pendant le test. Aucune demande ne sort."""
    answers: list[Any] = [Fetched("ventes.csv", sales)]

    def fetch(path: str) -> Fetched:
        assert path == "/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/export?format=csv&gid=7"
        if isinstance(answers[0], Exception):
            raise answers[0]
        found: Fetched = answers[0]
        return found

    monkeypatch.setattr("tamis_api.schedules.fetch", fetch)
    return answers


def night(tamis: Tamis) -> dict[str, int]:
    answer = tamis.http.post("/v1/maintenance/schedules", headers=NIGHT)
    assert answer.status_code == 200, answer.text
    found: dict[str, int] = answer.json()
    return found


def test_the_next_day_is_never_today() -> None:
    monday = date(2026, 12, 28)
    assert _next(1, monday) == date(2027, 1, 4)
    assert _next(2, monday) == date(2026, 12, 29)
    assert _next(1, date(2026, 12, 27)) == monday


def test_a_sheet_is_read_again_every_week(
    tamis: Tamis, site: Site, google: list[Any], sales: bytes
) -> None:
    awa, ben = join(tamis), join(tamis, "ben@exemple.org")
    post(tamis, "notices/mail", awa, jobs=True)
    made = plan(tamis, awa)
    assert made.status_code == 201, made.text
    assert made.json()["paused"] is None and made.json()["last_job"] is None
    # Le lien ouvre la feuille : ni l'API ne le redonne, ni la base ne le montre.
    assert (
        "1AbCd" not in made.text and b"1AbCd" not in tamis.sql("SELECT link FROM schedules")[0][0]
    )
    assert tamis.http.get("/v1/schedules", headers=ben).json() == []
    assert night(tamis) == {"started": 0, "failed": 0, "waiting": 0}
    tamis.sql("UPDATE schedules SET next_run = now()::date")
    assert night(tamis) == {"started": 1, "failed": 0, "waiting": 0}
    assert night(tamis) == {"started": 0, "failed": 0, "waiting": 0}
    tamis.work()
    [job] = tamis.http.get("/v1/jobs", headers=awa).json()["items"]
    assert (job["status"], job["mode"], job["ai"]) == ("completed", "auto", False)
    [seen] = tamis.http.get("/v1/schedules", headers=awa).json()
    assert seen["last_job"] == job["id"] and date.fromisoformat(seen["next_run"]) > date.today()
    # Elle compte dans les analyses du jour, prévient dans l'espace et par e-mail.
    assert tamis.http.get("/v1/me", headers=awa).json()["used_today"] == 1
    assert [(n["kind"], n["job_id"]) for n in notices(tamis, awa)] == [("ready", job["id"])]
    assert tamis.dispatcher.postman.deliver() == 1 and site.received[0]["kind"] == "ready"


def test_a_sheet_that_closes_is_said_then_left_alone(
    tamis: Tamis, site: Site, google: list[Any]
) -> None:
    awa = join(tamis)
    post(tamis, "notices/mail", awa, jobs=True)
    id_ = plan(tamis, awa).json()["id"]
    google[0] = ApiError(422, "sheet_private", "Cette feuille n'est pas publique.")
    for turn in range(1, 4):
        tamis.sql("UPDATE schedules SET next_run = now()::date")
        assert night(tamis)["failed"] == 1
        [seen] = tamis.http.get("/v1/schedules", headers=awa).json()
        assert seen["last_error"] == "sheet_private"
        assert seen["paused"] == ("failures" if turn == 3 else None)
    tamis.sql("UPDATE schedules SET next_run = now()::date")
    assert night(tamis) == {"started": 0, "failed": 0, "waiting": 0}
    assert [n["detail"] for n in notices(tamis, awa)] == ["failures", "failed", "failed"]
    assert tamis.dispatcher.postman.deliver() == 3
    assert {sent["kind"] for sent in site.received} == {"schedule"}
    # Réparée, elle repart ; supprimée, son lien disparaît.
    again = post(tamis, f"schedules/{id_}/pause", awa, paused=False).json()
    assert again["paused"] is None
    assert tamis.http.delete(f"/v1/schedules/{id_}", headers=awa).status_code == 204
    assert tamis.sql("SELECT count(*) FROM schedules") == [(0,)]


def test_a_full_day_waits_for_tomorrow(tamis: Tamis, google: list[Any]) -> None:
    awa = join(tamis)
    plan(tamis, awa)
    tamis.sql("UPDATE schedules SET next_run = now()::date")
    tamis.sql("INSERT INTO usage_daily (client_id, jobs) SELECT id, 5 FROM clients")
    assert night(tamis) == {"started": 0, "failed": 0, "waiting": 1}
    assert notices(tamis, awa) == []
    tamis.sql("DELETE FROM usage_daily")
    assert night(tamis)["started"] == 1


def test_who_no_longer_comes_is_no_longer_read(tamis: Tamis, google: list[Any]) -> None:
    awa = join(tamis)
    plan(tamis, awa)
    tamis.sql("UPDATE schedules SET next_run = now()::date")
    tamis.sql("UPDATE clients SET last_used_at = now() - interval '61 days'")
    assert night(tamis) == {"started": 0, "failed": 0, "waiting": 0}
    assert tamis.http.get("/v1/schedules", headers=awa).json()[0]["paused"] == "away"


def test_schedules_have_limits(tamis: Tamis, google: list[Any]) -> None:
    awa, ben = join(tamis), join(tamis, "ben@exemple.org")
    assert plan(tamis, awa, consent=False).status_code == 422
    assert plan(tamis, awa, url="https://exemple.org/feuille").status_code == 422
    assert plan(tamis, awa, weekday=8).status_code == 422
    assert plan(tamis, tamis.key()).status_code == 403
    for _ in range(3):
        id_ = plan(tamis, awa).json()["id"]
    assert error(plan(tamis, awa)) == (409, "too_many_schedules")
    assert tamis.http.delete(f"/v1/schedules/{id_}", headers=ben).status_code == 404
    assert post(tamis, f"schedules/{id_}/pause", ben, paused=True).status_code == 404
    assert tamis.http.post("/v1/maintenance/schedules", headers=awa).status_code == 401
    # Le site n'écrit jamais lui-même une lettre.
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        url = tamis.url.replace(tamis.url.split("//")[1].split("@")[0], "tamis_api:test", 1)
        with psycopg.connect(url) as db:
            db.execute("SELECT * FROM letters")
