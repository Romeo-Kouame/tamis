"""Entrer avec son mot de passe, le changer, et être prévenu d'un nouveau nombre d'analyses."""

from collections.abc import Callable
from typing import Any

import psycopg
import pytest
from helpers import PASSWORD, RELAY, Tamis
from tamis_api.purge import purge
from test_entry import post, session
from test_members import MAIL, error, join

GOOD, OTHER = "le riz de maman", "une autre phrase"


def enter(
    tamis: Tamis, password: str = GOOD, email: str = MAIL, place: str = "1", **more: Any
) -> Any:
    headers = {**RELAY, "X-Visitor-IP": f"203.0.113.{place}"}
    return post(tamis, "session", headers, email=email, password=password, **more)


def test_an_address_and_a_password_are_enough(tamis: Tamis) -> None:
    awa = join(tamis)
    # Sans mot de passe, la réponse est la même que pour une adresse inconnue.
    for email in (MAIL, "inconnu@exemple.org"):
        assert error(enter(tamis, email=email)) == (401, "wrong_credentials")
    assert tamis.http.get("/v1/entry", headers=awa).json()["has_password"] is False
    assert post(tamis, "password", awa, password=GOOD).status_code == 204
    assert GOOD not in str(tamis.sql("SELECT * FROM clients"))
    assert error(enter(tamis, "le riz de papa")) == (401, "wrong_credentials")
    opened = enter(tamis, email="Awa@Exemple.org ", remember=True)
    assert "Max-Age=7776000" in opened.headers["set-cookie"]
    me = tamis.http.get("/v1/me", headers=session(opened)).json()
    assert (me["kind"], me["email"]) == ("account", MAIL)
    assert tamis.http.get("/v1/entry", headers=session(opened)).json()["has_password"] is True
    # Sur un appareil partagé, rien ne reste.
    assert "Max-Age" not in enter(tamis).headers["set-cookie"]


def test_weak_passwords_are_refused(tamis: Tamis) -> None:
    awa = join(tamis, "aminata@exemple.org")
    for weak in ("court", "1111111111", "aminata2026!", "x" * 201):
        assert post(tamis, "password", awa, password=weak).status_code == 422
    assert tamis.sql("SELECT password_hash FROM clients") == [(None,)]


def test_a_new_password_asks_for_the_old_one(tamis: Tamis) -> None:
    awa, elsewhere = join(tamis), join(tamis)
    assert post(tamis, "password", awa, password=GOOD).status_code == 204
    # Un autre appareil a pu être ouvert par quelqu'un d'autre : il est déconnecté.
    assert tamis.http.get("/v1/me", headers=elsewhere).status_code == 401
    # Connexion toute fraîche, par un code par exemple : l'ancien n'est pas demandé.
    assert post(tamis, "password", awa, password=OTHER).status_code == 204
    # Donné quand même, il doit être juste : l'ignorer ferait croire à une vérification.
    careless = post(tamis, "password", awa, password=GOOD, current="pas celui-là")
    assert error(careless) == (403, "wrong_current")
    tamis.sql("UPDATE sessions SET created_at = now() - interval '16 minutes'")
    assert error(post(tamis, "password", awa, password=GOOD)) == (403, "current_needed")
    wrong = post(tamis, "password", awa, password=GOOD, current="pas celui-là")
    assert error(wrong) == (403, "wrong_current")
    right = post(tamis, "password", awa, password=GOOD, current=OTHER)
    assert right.status_code == 204
    assert enter(tamis, OTHER).status_code == 401
    assert enter(tamis).status_code == 204


def test_guessing_from_everywhere_stops_too(tamis: Tamis) -> None:
    post(tamis, "password", join(tamis), password=GOOD)
    tried = [enter(tamis, "au hasard !", place=str(i // 4)).status_code for i in range(24)]
    assert tried == [401] * 20 + [429] * 4
    # Une adresse inconnue s'arrête au même moment : rien ne dit qui a un compte.
    unknown = [
        enter(tamis, "au hasard !", "rien@exemple.org", str(100 + i // 4)).status_code
        for i in range(24)
    ]
    assert unknown == tried


def test_blocked_and_owner(tamis: Tamis) -> None:
    owner, awa = tamis.owner(), join(tamis)
    post(tamis, "password", awa, password=GOOD)
    assert error(post(tamis, "password", owner, password=GOOD)) == (403, "accounts_only")
    key = {**RELAY, **tamis.key()}
    assert error(post(tamis, "password", key, password=GOOD)) == (403, "session_only")
    tamis.sql("UPDATE clients SET revoked_at = now() WHERE kind = 'account'")
    assert error(enter(tamis)) == (403, "blocked")
    # Sans le bon mot de passe, le blocage n'est pas révélé.
    assert error(enter(tamis, "au hasard !")) == (401, "wrong_credentials")
    kept = enter(tamis, PASSWORD, "moi@exemple.org", remember=True)
    assert "Max-Age=43200" in kept.headers["set-cookie"]


def test_the_database_keeps_the_owner_password(tamis: Tamis) -> None:
    tamis.owner()
    url = tamis.app.state.services.settings.database_system
    with psycopg.connect(url) as db, pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute("UPDATE clients SET password_hash = 'x'")


# --- Nombre d'analyses et avis ---


def quota(tamis: Tamis, who: dict[str, str], n: Any) -> Any:
    ((id_,),) = tamis.sql("SELECT id FROM clients WHERE email = %s", MAIL)
    return post(tamis, f"accounts/{id_}/quota", who, daily_quota=n)


def test_the_owner_changes_a_quota_and_the_account_is_told(tamis: Tamis) -> None:
    owner, awa, koffi = tamis.owner(), join(tamis), join(tamis, "koffi@exemple.org")
    assert quota(tamis, owner, 12).json() == {
        "email": MAIL, "before": 5, "after": 12, "mail": True,
    }  # fmt: skip
    assert tamis.http.get("/v1/me", headers=awa).json()["daily_quota"] == 12
    (told,) = tamis.http.get("/v1/notices", headers=awa).json()
    assert (told["before"], told["after"], told["read"]) == (5, 12, False)
    assert tamis.http.get("/v1/notices", headers=koffi).json() == []
    post(tamis, "notices/read", koffi)
    assert tamis.http.get("/v1/notices", headers=awa).json()[0]["read"] is False
    assert post(tamis, "notices/read", awa).status_code == 204
    assert tamis.http.get("/v1/notices", headers=awa).json()[0]["read"] is True
    # Le même nombre : ni avis ni e-mail. Un compte qui n'en veut pas n'en reçoit pas.
    assert quota(tamis, owner, 12).json()["mail"] is False
    assert post(tamis, "notices/mail", awa, mail=False).status_code == 204
    assert quota(tamis, owner, 3).json()["mail"] is False
    assert len(tamis.http.get("/v1/notices", headers=awa).json()) == 2


def test_only_the_owner_changes_a_quota(tamis: Tamis) -> None:
    owner, awa = tamis.owner(), join(tamis)
    assert error(quota(tamis, awa, 50)) == (403, "owner_only")
    for wrong in (0, 101, "beaucoup"):
        assert quota(tamis, owner, wrong).status_code == 422
    ((me,),) = tamis.sql("SELECT id FROM clients WHERE kind = 'owner'")
    assert post(tamis, f"accounts/{me}/quota", owner, daily_quota=5).status_code == 404
    assert tamis.sql("SELECT count(*) FROM notices") == [(0,)]


def test_a_bigger_quota_also_raises_the_shared_limit(
    start: Callable[..., Tamis], sales: bytes
) -> None:
    tamis = start(accounts_daily_jobs=1)
    owner, awa = tamis.owner(), join(tamis)
    assert tamis.send(awa, sales).status_code == 202
    assert error(tamis.send(awa, sales)) == (429, "site_quota_reached")
    quota(tamis, owner, 6)
    assert tamis.http.get("/v1/accounts", headers=owner).json()["daily_limit"] == 2
    assert tamis.send(awa, sales).status_code == 202


def test_notices_leave_after_ninety_days(tamis: Tamis) -> None:
    owner, awa = tamis.owner(), join(tamis)
    quota(tamis, owner, 9)
    tamis.sql("UPDATE notices SET created_at = now() - interval '91 days'")
    purge(tamis.app.state.services)
    assert tamis.http.get("/v1/notices", headers=awa).json() == []
