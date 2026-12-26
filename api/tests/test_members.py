"""Comptes ouverts par e-mail : codes, quotas, blocage et suppression."""

from collections.abc import Callable
from typing import Any

import psycopg
import pytest
from helpers import PASSWORD, RELAY, Tamis
from tamis_api.purge import purge

MAIL = "awa@exemple.org"


def ask(tamis: Tamis, email: str = MAIL, address: str = "1.1.1.1") -> Any:
    headers = {**RELAY, "X-Visitor-IP": address}
    return tamis.http.post("/v1/codes", json={"email": email}, headers=headers)


def check(tamis: Tamis, code: str, email: str = MAIL, consent: bool = True) -> Any:
    sent = {"email": email, "code": code, "consent": consent}
    answer = tamis.http.post("/v1/codes/check", json=sent, headers=RELAY)
    tamis.http.cookies.clear()
    return answer


def join(tamis: Tamis, email: str = MAIL) -> dict[str, str]:
    """En-têtes d'une personne connectée à son compte."""
    answer = check(tamis, ask(tamis, email).json()["code"], email)
    assert answer.status_code == 204, answer.text
    return {**RELAY, "Cookie": answer.headers["set-cookie"].split(";")[0]}


def error(answer: Any) -> tuple[int, str]:
    return answer.status_code, answer.json()["error"]["code"]


def other(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06}"


def test_a_code_opens_an_account_once_the_rules_are_accepted(tamis: Tamis) -> None:
    issued = ask(tamis, "Awa@Exemple.org").json()
    assert issued["email"] == MAIL and len(issued["code"]) == 6
    assert issued["code"] not in str(tamis.sql("SELECT * FROM login_codes"))
    assert error(check(tamis, issued["code"], consent=False)) == (409, "consent_needed")
    assert tamis.sql("SELECT count(*) FROM clients") == [(0,)]
    opened = check(tamis, issued["code"])
    cookie = opened.headers["set-cookie"]
    assert opened.status_code == 204 and "HttpOnly" in cookie and "SameSite=strict" in cookie
    me = {**RELAY, "Cookie": cookie.split(";")[0]}
    assert tamis.http.get("/v1/me", headers=me).json() == {
        "kind": "account", "name": "awa", "email": MAIL, "daily_quota": 5, "used_today": 0,
    }  # fmt: skip
    # Un code ne sert qu'une fois. La deuxième connexion ne redemande pas l'accord.
    assert error(check(tamis, issued["code"])) == (400, "wrong_code")
    assert check(tamis, ask(tamis).json()["code"], consent=False).status_code == 204
    assert tamis.sql("SELECT count(*) FROM clients") == [(1,)]


def test_codes_stay_between_the_site_and_the_api(tamis: Tamis) -> None:
    assert tamis.http.post("/v1/codes", json={"email": MAIL}).status_code == 404
    given = {"email": MAIL, "code": "123456"}
    assert tamis.http.post("/v1/codes/check", json=given).status_code == 404
    assert "/v1/codes" not in tamis.http.get("/openapi.json").text


def test_guessing_stops_after_five_tries(tamis: Tamis) -> None:
    code = ask(tamis).json()["code"]
    for _ in range(5):
        assert error(check(tamis, other(code))) == (400, "wrong_code")
    assert error(check(tamis, code)) == (400, "wrong_code")


def test_old_or_replaced_codes_are_refused(tamis: Tamis) -> None:
    first = ask(tamis).json()["code"]
    second = ask(tamis).json()["code"]
    if first != second:
        assert error(check(tamis, first)) == (400, "wrong_code")
    assert error(check(tamis, second, "koffi@exemple.org")) == (400, "wrong_code")
    tamis.sql("UPDATE login_codes SET created_at = now() - interval '11 minutes'")
    assert error(check(tamis, second)) == (400, "wrong_code")


def test_nobody_floods_a_mailbox(tamis: Tamis) -> None:
    for i in range(5):
        assert ask(tamis, address=f"1.1.1.{i}").status_code == 201
    assert ask(tamis, address="2.2.2.2").status_code == 429
    tamis.sql(
        "INSERT INTO login_codes (email, code_hash)"
        " SELECT i || '@x.co', sha256('x') FROM generate_series(1, 195) AS i"
    )
    assert ask(tamis, "koffi@exemple.org", "3.3.3.3").status_code == 429


def test_the_owner_keeps_a_password(tamis: Tamis) -> None:
    tamis.owner()
    for _ in range(5):
        assert ask(tamis, "moi@exemple.org").json() == {"email": "moi@exemple.org", "code": None}
    # Même limite que les autres adresses : rien ne dit qui est le propriétaire.
    assert ask(tamis, "moi@exemple.org").status_code == 429
    login = {"email": MAIL, "password": PASSWORD}
    join(tamis)
    assert tamis.http.post("/v1/session", json=login, headers=RELAY).status_code == 401


def test_an_account_analyses_alone_and_within_its_quota(tamis: Tamis, sales: bytes) -> None:
    owner, awa, koffi = tamis.owner(), join(tamis), join(tamis, "koffi@exemple.org")
    token = tamis.http.post("/v1/file-tokens", json={}, headers=awa).json()["token"]
    job = tamis.send({"Authorization": f"Bearer {token}"}, sales, mode="auto", ai="false").json()
    tamis.work()
    path = f"/v1/jobs/{job['id']}"
    assert tamis.http.get(f"{path}/result", headers=awa).status_code == 200
    for stranger in (koffi, owner):
        assert tamis.http.get(path, headers=stranger).status_code == 404
    for method, private in (
        ("GET", "/v1/keys"), ("GET", "/v1/messages"), ("GET", "/v1/accounts"),
        ("POST", "/v1/keys"), ("GET", "/v1/subscribers"),
    ):  # fmt: skip
        answer = tamis.http.request(method, private, json={"name": "x"}, headers=awa)
        assert error(answer) == (403, "owner_only")
    tamis.sql("UPDATE usage_daily SET jobs = 5")
    assert error(tamis.send(awa, sales)) == (429, "quota_reached")


def test_accounts_share_a_daily_limit(start: Callable[..., Tamis], sales: bytes) -> None:
    tamis = start(accounts_daily_jobs=1)
    owner, awa, koffi = tamis.owner(), join(tamis), join(tamis, "koffi@exemple.org")
    assert tamis.send(awa, sales).status_code == 202
    assert error(tamis.send(koffi, sales)) == (429, "site_quota_reached")
    # Refusée par le plafond commun, l'analyse n'est pas décomptée. Les clés n'y sont pas soumises.
    assert tamis.http.get("/v1/me", headers=koffi).json()["used_today"] == 0
    assert tamis.send(tamis.key(), sales).status_code == 202
    listed = tamis.http.get("/v1/accounts", headers=owner).json()
    assert (listed["used_today"], listed["daily_limit"]) == (1, 1)
    # Supprimer son compte ne rend pas les analyses du jour à tout le monde.
    assert tamis.http.delete("/v1/me", headers=awa).status_code == 204
    assert error(tamis.send(koffi, sales)) == (429, "site_quota_reached")


def test_deleting_an_account_erases_everything(tamis: Tamis, sales: bytes) -> None:
    awa = join(tamis)
    assert tamis.send(awa, sales, mode="auto", ai="false").status_code == 202
    tamis.work()
    assert list(tamis.folder.rglob("*.csv"))
    assert tamis.http.delete("/v1/me", headers=awa).status_code == 204
    for table in ("clients", "jobs", "sessions", "usage_daily"):
        assert tamis.sql(f"SELECT count(*) FROM {table}") == [(0,)], table  # noqa: S608
    assert not [f for f in tamis.folder.rglob("*") if f.is_file()]
    assert tamis.http.get("/v1/me", headers=awa).status_code == 401


def test_the_owner_blocks_unblocks_and_deletes(tamis: Tamis, sales: bytes) -> None:
    owner, awa = tamis.owner(), join(tamis)
    assert tamis.send(awa, sales).status_code == 202
    listed = tamis.http.get("/v1/accounts", headers=owner).json()["accounts"]
    assert (listed[0]["email"], listed[0]["used_today"], listed[0]["blocked"]) == (MAIL, 1, False)
    path = f"/v1/accounts/{listed[0]['id']}"
    done = tamis.http.post(f"{path}/block", json={"blocked": True}, headers=owner)
    assert done.status_code == 204
    assert tamis.http.get("/v1/me", headers=awa).status_code == 401
    assert error(check(tamis, ask(tamis).json()["code"])) == (403, "blocked")
    tamis.http.post(f"{path}/block", json={"blocked": False}, headers=owner)
    awa = join(tamis)
    assert tamis.http.delete(path, headers=awa).status_code == 403
    assert tamis.http.delete(path, headers=owner).status_code == 204
    assert tamis.http.get("/v1/me", headers=awa).status_code == 401
    assert tamis.http.delete(path, headers=owner).status_code == 404


def test_only_accounts_are_deleted_this_way(tamis: Tamis) -> None:
    owner, awa = tamis.owner(), tamis.key()
    assert error(tamis.http.delete("/v1/me", headers=owner)) == (403, "accounts_only")
    assert error(tamis.http.delete("/v1/me", headers=awa)) == (403, "session_only")
    me = tamis.sql("SELECT id FROM clients WHERE kind = 'owner'")[0][0]
    assert tamis.http.delete(f"/v1/accounts/{me}", headers=owner).status_code == 404


def test_the_database_itself_protects_the_owner(tamis: Tamis) -> None:
    """Même avec le rôle système, seul un compte peut être créé ou supprimé."""
    tamis.owner()
    url = tamis.app.state.services.settings.database_system
    with psycopg.connect(url) as db:
        assert db.execute("DELETE FROM clients").rowcount == 0
    with psycopg.connect(url) as db, pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute("INSERT INTO clients (kind, name, email) VALUES ('owner', 'x', 'x@x.co')")


def test_forgotten_accounts_leave(tamis: Tamis) -> None:
    join(tamis)
    join(tamis, "koffi@exemple.org")
    tamis.sql(
        "UPDATE clients SET last_used_at = now() - interval '13 months' WHERE email = %s", MAIL
    )
    tamis.sql("UPDATE login_codes SET created_at = now() - interval '2 days'")
    purge(tamis.app.state.services)
    assert tamis.sql("SELECT email FROM clients") == [("koffi@exemple.org",)]
    assert tamis.sql("SELECT count(*) FROM login_codes") == [(0,)]
