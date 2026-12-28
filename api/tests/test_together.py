"""Commentaires d'un partage, annonces aux inscrits, état du service, double vérification."""

import base64
import time
from collections.abc import Callable
from typing import Any

import psycopg
import pytest
from helpers import PASSWORD, RELAY, Tamis
from tamis_api import admin
from tamis_api.purge import purge
from tamis_api.second_factor import PERIOD, code_at
from test_entry import post, session
from test_members import error, join

TOKEN = "jeton-de-maintenance"  # noqa: S105
OTHER = "autre-mot-de-passe"


# --- Commentaires ---


def shared_job(tamis: Tamis, who: dict[str, str], sales: bytes, **options: Any) -> tuple[str, str]:
    job = tamis.send(who, sales, mode="auto").json()["id"]
    tamis.work()
    made = post(tamis, f"jobs/{job}/share", who, **options).json()
    return job, made["url"].split("#")[1]


def write(tamis: Tamis, token: str, body: str = "Bravo !", **more: Any) -> Any:
    return post(tamis, "shared/comments", RELAY, token=token, name="Ben", body=body, **more)


def test_comments_are_closed_by_default(tamis: Tamis, sales: bytes) -> None:
    job, token = shared_job(tamis, join(tamis), sales)
    assert post(tamis, "shared", RELAY, token=token).json()["comments"] is None
    assert error(write(tamis, token)) == (403, "comments_closed")
    assert write(tamis, "partage_" + "a" * 43).status_code == 404
    answer = tamis.http.post(
        "/v1/shared/comments", json={"token": token, "name": "Ben", "body": "x"}
    )
    assert answer.status_code == 404  # le site seulement


def test_a_reader_writes_and_the_owner_answers(tamis: Tamis, sales: bytes) -> None:
    awa, zoe = join(tamis), join(tamis, "zoe@exemple.org")
    job, token = shared_job(tamis, awa, sales, comments=True)
    assert post(tamis, "shared", RELAY, token=token).json()["comments"] == []
    [first] = write(tamis, token, "Et <b>Korhogo</b> ?").json()
    assert (first["author"], first["body"]) == ("Ben", "Et <b>Korhogo</b> ?")
    write(tamis, token, "Encore moi.")
    assert write(tamis, token, "Robot", website="x").status_code == 200
    # Un seul avis, tant qu'il n'est pas lu.
    [notice] = tamis.http.get("/v1/notices", headers=awa).json()
    assert (notice["kind"], notice["job_id"]) == ("comment", job)
    path = f"/v1/jobs/{job}/comments"
    answered = post(tamis, f"jobs/{job}/comments", awa, body="Bonne question.").json()
    assert [c["author"] for c in answered] == ["Ben", "Ben", None]
    seen = post(tamis, "shared", RELAY, token=token).json()["comments"]
    assert [c["body"] for c in seen] == ["Et <b>Korhogo</b> ?", "Encore moi.", "Bonne question."]
    for headers in (zoe, tamis.key()):
        assert tamis.http.get(path, headers=headers).status_code == 404
        assert tamis.http.delete(f"{path}/{first['id']}", headers=headers).status_code == 404
    left = tamis.http.delete(f"{path}/{first['id']}", headers=awa).json()
    assert len(left) == 2
    # Un lien refermé aux commentaires, puis des fichiers effacés : les mots partent avec.
    token = post(tamis, f"jobs/{job}/share", awa).json()["url"].split("#")[1]
    assert error(write(tamis, token)) == (403, "comments_closed")
    tamis.sql("UPDATE jobs SET expires_at = now() - interval '1 minute'")
    purge(tamis.app.state.services)
    assert tamis.sql("SELECT count(*) FROM share_comments") == [(0,)]


def test_comments_have_a_limit(tamis: Tamis, sales: bytes, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("tamis_api.comments.MOST", 2)
    _, token = shared_job(tamis, join(tamis), sales, comments=True)
    assert [write(tamis, token).status_code for _ in range(3)] == [200, 200, 409]
    assert write(tamis, token, "x" * 1001).status_code == 422


# --- Annonces ---


def subscribe(tamis: Tamis, *emails: str) -> None:
    for email in emails:
        tamis.sql("INSERT INTO subscribers (email) VALUES (%s)", email)


def test_an_announcement_reaches_each_subscriber_once(tamis: Tamis) -> None:
    owner = tamis.owner()
    subscribe(tamis, *(f"p{i}@exemple.org" for i in range(7)))
    made = post(tamis, "mailings", owner, subject="Du neuf", body="Tamis parle anglais.").json()
    assert made["left"] == 7
    again = post(tamis, "mailings", owner, subject="Encore", body="Une autre annonce.")
    assert error(again) == (409, "mailing_open")
    subscribe(tamis, "tard@exemple.org")  # elle recevra la suivante
    path, reached = f"mailings/{made['id']}", list[str]()
    for size, left in ((5, 2), (2, 0)):
        batch = post(tamis, f"{path}/next", owner).json()
        assert (len(batch["emails"]), batch["left"], batch["tomorrow"]) == (size, left, False)
        reached += batch["emails"]
        seen = post(tamis, f"{path}/report", owner, sent=size - 1, failed=1).json()
    assert len(set(reached)) == 7 and "tard@exemple.org" not in reached
    assert (seen["sent"], seen["failed"], seen["left"]) == (5, 2, 0) and seen["finished_at"]
    assert post(tamis, f"{path}/next", owner).status_code == 404
    assert "@" not in tamis.http.get("/v1/mailings", headers=owner).text


def test_announcements_stop_at_the_daily_limit(
    tamis: Tamis, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("tamis_api.mailings.PER_DAY", 6)
    owner = tamis.owner()
    subscribe(tamis, *(f"p{i}@exemple.org" for i in range(8)))
    id_ = post(tamis, "mailings", owner, subject="Du neuf", body="Une annonce.").json()["id"]
    sizes = [post(tamis, f"mailings/{id_}/next", owner).json() for _ in range(3)]
    assert [len(b["emails"]) for b in sizes] == [5, 1, 0] and sizes[2]["tomorrow"] is True
    tamis.sql(
        "UPDATE subscribers SET mailed_at = now() - interval '2 days' WHERE mailed_at IS NOT NULL"
    )
    assert len(post(tamis, f"mailings/{id_}/next", owner).json()["emails"]) == 2


def test_only_the_owner_announces(tamis: Tamis) -> None:
    awa, owner = join(tamis), tamis.owner()
    asked = {"subject": "Du neuf", "body": "Une annonce."}
    assert post(tamis, "mailings", awa, **asked).status_code == 403
    id_ = post(tamis, "mailings", owner, **asked).json()["id"]
    for headers in (awa, {"Cookie": owner["Cookie"]}):  # le site seulement, et le propriétaire
        assert post(tamis, f"mailings/{id_}/next", headers).status_code in (401, 403, 404)
    assert tamis.http.delete(f"/v1/mailings/{id_}", headers=awa).status_code == 403
    assert tamis.http.delete(f"/v1/mailings/{id_}", headers=owner).status_code == 204


# --- État du service ---


def test_checks_are_shown_by_day(start: Callable[..., Tamis]) -> None:
    tamis = start(maintenance_token=TOKEN)
    checks = [
        {"at": "2026-12-01T06:43:00Z", "site": True, "api": True, "base": True},
        {"at": "2026-12-01T18:43:00Z", "site": True, "api": False, "base": False},
    ]
    night = {"Authorization": f"Bearer {TOKEN}"}
    tamis.sql("DELETE FROM status_checks")
    assert post(tamis, "maintenance/checks", {}, checks=checks).status_code == 401
    for _ in range(2):  # un envoi répété ne compte pas double
        assert post(tamis, "maintenance/checks", night, checks=checks).status_code == 204
    tamis.sql(
        "UPDATE status_checks SET at ="
        " date_trunc('day', now() - interval '1 day') + (at - '2026-12-01')"
    )
    state = tamis.http.get("/v1/status", headers=RELAY).json()
    [day] = state["days"]
    assert (day["checks"], day["site"], day["api"], day["base"]) == (2, 2, 1, 1)
    assert state["last"] and state["ai"] is False
    assert tamis.http.get("/v1/status").status_code == 404


# --- Double vérification ---


def now_code(secret: str, shift: int = 0) -> str:
    return code_at(base64.b32decode(secret), int(time.time()) // PERIOD + shift)


def activate(tamis: Tamis, owner: dict[str, str]) -> tuple[str, list[str]]:
    made = post(tamis, "second-factor/start", owner, password=PASSWORD).json()
    assert made["uri"].startswith("otpauth://totp/Tamis%3Amoi%40exemple.org?secret=")
    done = post(tamis, "second-factor/confirm", owner, code=now_code(made["secret"], -1))
    assert done.status_code == 200, done.text
    return made["secret"], done.json()["codes"]


def password_step(tamis: Tamis) -> Any:
    return post(tamis, "session", RELAY, email="moi@exemple.org", password=PASSWORD)


def second(tamis: Tamis, ticket: str, code: str) -> Any:
    return post(tamis, "session/second", RELAY, ticket=ticket, code=code)


def test_the_code_follows_the_standard() -> None:
    """Valeurs de la RFC 6238, réduites à six chiffres."""
    secret = b"12345678901234567890"
    assert [code_at(secret, t // 30) for t in (59, 1111111109, 20000000000)] == [
        "287082", "081804", "353130",
    ]  # fmt: skip


def test_the_password_alone_no_longer_opens(tamis: Tamis) -> None:
    owner = tamis.owner()
    wrong = post(tamis, "second-factor/start", owner, password=OTHER)
    assert error(wrong) == (403, "wrong_current")
    secret, codes = activate(tamis, owner)
    assert len(set(codes)) == 8
    kept = str(tamis.sql("SELECT * FROM second_factors"))
    assert secret not in kept and codes[0] not in kept
    first = password_step(tamis)
    assert first.status_code == 200 and "set-cookie" not in first.headers
    ticket = first.json()["ticket"]
    # Le billet n'ouvre rien à lui seul, et un code déjà servi non plus.
    assert tamis.http.get(
        "/v1/me", headers={**RELAY, "Cookie": f"tamis_session={ticket}"}
    ).status_code == 401  # fmt: skip
    assert error(second(tamis, ticket, now_code(secret, -1))) == (400, "wrong_code")
    opened = second(tamis, ticket, now_code(secret))
    assert opened.status_code == 204
    assert tamis.http.get("/v1/me", headers=session(opened)).json()["kind"] == "owner"
    assert error(second(tamis, ticket, now_code(secret, 1))) == (401, "ticket_expired")
    # Un code de secours, tapé à sa façon, une seule fois.
    ticket = password_step(tamis).json()["ticket"]
    assert second(tamis, ticket, f" {codes[0].upper()} ").status_code == 204
    ticket = password_step(tamis).json()["ticket"]
    assert error(second(tamis, ticket, codes[0])) == (400, "wrong_code")
    state = tamis.http.get("/v1/second-factor", headers=owner).json()
    assert state["spares"] == 7 and state["confirmed_at"]


def test_codes_cannot_be_guessed(tamis: Tamis) -> None:
    secret, _ = activate(tamis, tamis.owner())
    good = {now_code(secret, shift) for shift in (-1, 0, 1, 2)}
    bad = next(
        code for code in ("000000", "111111", "222222", "333333", "444444") if code not in good
    )
    for _ in range(2):  # reprendre un billet ne rend pas d'essais
        ticket = password_step(tamis).json()["ticket"]
        for _ in range(4):
            assert error(second(tamis, ticket, bad)) == (400, "wrong_code")
    ticket = password_step(tamis).json()["ticket"]
    assert error(second(tamis, ticket, now_code(secret))) == (429, "too_many_attempts")


def test_the_owner_can_stop_it(tamis: Tamis, capsys: pytest.CaptureFixture[str]) -> None:
    owner = tamis.owner()
    secret, codes = activate(tamis, owner)
    again = post(tamis, "second-factor/start", owner, password=PASSWORD)
    assert error(again) == (409, "already_active")
    path = "second-factor/stop"
    assert post(tamis, path, owner, password=OTHER, code=codes[0]).status_code == 403
    assert post(tamis, path, owner, password=PASSWORD, code="000000x").status_code == 400
    assert post(tamis, path, owner, password=PASSWORD, code=codes[1]).status_code == 204
    assert password_step(tamis).status_code == 204
    # Téléphone et codes perdus : la commande, depuis le PC.
    activate(tamis, owner)
    with psycopg.connect(tamis.url) as db:
        assert admin._no_second_factor(db) == 0
        assert admin._no_second_factor(db) == 1
    assert "arrêtée" in capsys.readouterr().out
    assert password_step(tamis).status_code == 204


def test_only_the_owner_has_it(tamis: Tamis) -> None:
    awa = join(tamis)
    assert tamis.http.get("/v1/second-factor", headers=awa).status_code == 403
    assert post(tamis, "second-factor/start", awa, password=OTHER).status_code == 403
