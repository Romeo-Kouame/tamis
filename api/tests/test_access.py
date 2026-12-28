"""Qui a accès à quoi : clés, session, relais, jetons et limites."""

import asyncio
import base64
import hashlib
import io
import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

import pytest
from helpers import PASSWORD, RELAY, Tamis
from starlette.types import Message
from tamis_api import admin
from tamis_api.security import RateLimiter, hash_password, password_matches


def code(answer) -> str:  # type: ignore[no-untyped-def]
    return answer.json()["error"]["code"]


def test_health_and_docs_are_public(tamis: Tamis) -> None:
    assert tamis.http.get("/health").json() == {"status": "ok"}
    paths = tamis.http.get("/openapi.json").json()["paths"]
    assert "/v1/jobs/{job_id}/decisions" in paths
    assert "file" in str(paths["/v1/jobs"]["post"]["requestBody"])


def test_pages_run_nothing_unexpected(tamis: Tamis) -> None:
    page = tamis.http.get("/docs")
    policy = page.headers["content-security-policy"]
    script = page.text.split("<script>")[1].split("</script>")[0]
    seal = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    assert f"'sha256-{seal}'" in policy and "script-src 'unsafe" not in policy
    assert page.text.count("https://") == page.text.count(' integrity="sha384-') == 2
    for path in ("/health", "/v1/jobs", "/nulle-part"):
        policy = tamis.http.get(path).headers["content-security-policy"]
        assert policy == "default-src 'none'; frame-ancestors 'none'"


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer tamis_" + "x" * 43},
        {"Authorization": b"Bearer n'importe quoi".decode("latin-1")},
        {"Authorization": "Basic YTpi"},
        {"Cookie": "tamis_session=" + "x" * 43, **RELAY},
    ],
)
def test_unknown_visitors_are_refused(tamis: Tamis, headers: dict[str, str]) -> None:
    for method, path in (("GET", "/v1/jobs"), ("POST", "/v1/jobs"), ("GET", "/v1/keys")):
        answer = tamis.http.request(method, path, headers=headers)
        assert answer.status_code == 401
        assert code(answer) == "unauthorized"
        assert answer.json()["error"]["request_id"] == answer.headers["x-request-id"]


def test_body_is_not_read_before_the_key_is_checked(tamis: Tamis) -> None:
    sent = []

    async def receive() -> dict[str, object]:
        raise AssertionError("le corps a été lu")

    async def send(message: dict[str, object]) -> None:
        sent.append(message)

    scope = {
        "type": "http", "method": "POST", "path": "/v1/jobs", "raw_path": b"/v1/jobs",
        "query_string": b"", "http_version": "1.1", "scheme": "http", "root_path": "",
        "headers": [(b"content-type", b"multipart/form-data; boundary=x")],
        "client": ("127.0.0.1", 1), "server": ("test", 80), "app": tamis.app, "state": {},
    }  # fmt: skip
    asyncio.run(tamis.app(scope, receive, send))
    assert sent[0]["status"] == 401


def test_slow_and_heavy_bodies_are_cut(tamis: Tamis, monkeypatch: pytest.MonkeyPatch) -> None:
    """Le corps est lu avant la clé : il doit rester petit et arriver vite."""
    heavy = {"email": "a@b.ci", "password": "x" * 70_000}
    answer = tamis.http.post("/v1/session", json=heavy, headers=RELAY)
    assert (answer.status_code, code(answer)) == (413, "too_large")
    monkeypatch.setattr("tamis_api.main.JSON_SECONDS", 0.2)
    sent: list[Message] = []

    async def attempt() -> None:
        first = iter([{"type": "http.request", "body": b"{", "more_body": True}])

        async def receive() -> Message:
            if message := next(first, None):
                return message
            await asyncio.sleep(30)
            raise AssertionError

        async def send(message: Message) -> None:
            sent.append(message)

        headers = [(b"content-type", b"application/json")]
        scope = {
            "type": "http",
            "method": "POST",
            "path": "/v1/session",
            "headers": headers,
            "query_string": b"",
            "client": ("1.1.1.1", 1),
            "app": tamis.app,
        }
        await tamis.app(scope, receive, send)

    asyncio.run(asyncio.wait_for(attempt(), 10))
    assert sent[0]["status"] == 408


def test_two_keys_never_see_each_other(tamis: Tamis, sales: bytes) -> None:
    awa, koffi, owner = tamis.key("Awa"), tamis.key("Koffi"), tamis.owner()
    job = tamis.send(awa, sales, mode="auto").json()["id"]
    tamis.work()
    paths = ["", "/preview", "/corrections", "/result", "/dashboard", "/files/csv", "/files/pdf"]
    for path in paths:
        assert tamis.http.get(f"/v1/jobs/{job}{path}", headers=awa).status_code == 200, path
        for other in (koffi, owner):  # même le propriétaire
            assert tamis.http.get(f"/v1/jobs/{job}{path}", headers=other).status_code == 404, path
    for other in (koffi, owner):
        url = f"/v1/jobs/{job}"
        assert tamis.http.get("/v1/jobs", headers=other).json()["items"] == []
        asked = tamis.http.post(f"{url}/query", json={"measure": "rows"}, headers=other)
        answered = tamis.http.post(f"{url}/decisions", json={"kind": "corrections"}, headers=other)
        assert asked.status_code == answered.status_code == 404
        assert tamis.http.delete(url, headers=other).status_code == 404
    assert tamis.http.get(f"/v1/jobs/{job}", headers=awa).json()["status"] == "completed"


def test_keys_from_creation_to_revocation(tamis: Tamis, sales: bytes) -> None:
    owner = tamis.owner()
    created = tamis.http.post("/v1/keys", json={"name": " Awa "}, headers=owner)
    assert created.status_code == 201
    key = created.json()
    assert key["name"] == "Awa" and key["daily_quota"] == 20
    assert key["key"].startswith(key["prefix"])
    awa = {"Authorization": f"Bearer {key['key']}"}

    assert tamis.send(awa, sales).status_code == 202
    me = tamis.http.get("/v1/me", headers=awa).json()
    assert me == {
        "kind": "key", "name": "Awa", "email": None, "daily_quota": 20, "used_today": 1,
    }  # fmt: skip
    listed = tamis.http.get("/v1/keys", headers=owner)
    assert key["key"] not in listed.text and "hash" not in listed.text
    assert listed.json()[0]["used_today"] == 1 and listed.json()[0]["last_used_at"]

    url = f"/v1/keys/{key['id']}"
    changed = tamis.http.patch(url, json={"daily_quota": 3}, headers=owner).json()
    assert (changed["name"], changed["daily_quota"]) == ("Awa", 3)
    for method, path in (("GET", "/v1/keys"), ("POST", "/v1/keys"), ("DELETE", url)):
        refused = tamis.http.request(method, path, json={"name": "x"}, headers=awa)
        assert (refused.status_code, code(refused)) == (403, "owner_only")

    assert tamis.http.delete(url, headers=owner).json()["revoked_at"]
    assert tamis.http.get("/v1/me", headers=awa).status_code == 401


def test_a_key_cannot_touch_the_owner_account(tamis: Tamis) -> None:
    owner = tamis.owner()
    ((id_,),) = tamis.sql("SELECT id FROM clients WHERE kind = 'owner'")
    assert tamis.http.delete(f"/v1/keys/{id_}", headers=owner).status_code == 404
    assert tamis.http.get("/v1/me", headers=owner).json()["kind"] == "owner"


def test_session_only_works_through_the_relay(tamis: Tamis) -> None:
    headers = tamis.owner()
    assert tamis.http.get("/v1/me", headers=headers).status_code == 200
    direct = {"Cookie": headers["Cookie"]}
    assert tamis.http.get("/v1/me", headers=direct).status_code == 401
    wrong = {**direct, "X-Relay-Secret": "essai"}
    assert tamis.http.get("/v1/me", headers=wrong).status_code == 401

    assert tamis.http.delete("/v1/session", headers=headers).status_code == 204
    assert tamis.http.get("/v1/me", headers=headers).status_code == 401


def test_session_cookie_and_expiry(start: Callable[..., Tamis]) -> None:
    tamis = start(online=True)
    headers = tamis.owner()
    login = {"email": "moi@exemple.org", "password": PASSWORD}
    cookie = tamis.http.post("/v1/session", json=login, headers=RELAY).headers["set-cookie"]
    for word in ("HttpOnly", "Secure", "SameSite=strict"):
        assert word in cookie
    tamis.sql("UPDATE sessions SET expires_at = now() - interval '1 second'")
    assert tamis.http.get("/v1/me", headers=headers).status_code == 401


def test_login_attempts_are_limited_even_when_simultaneous(tamis: Tamis) -> None:
    tamis.owner()

    def attempt(i: int) -> int:
        email = "moi@exemple.org" if i % 2 else "inconnu@exemple.org"
        login = {"email": email, "password": "faux"}
        visitor = {**RELAY, "X-Visitor-IP": "203.0.113.7"}
        answer = tamis.http.post("/v1/session", json=login, headers=visitor)
        if answer.status_code == 401:
            assert answer.json()["error"]["message"] == "Adresse ou mot de passe incorrect."
        return answer.status_code

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(attempt, range(12)))
    assert sorted(results) == [401] * 5 + [429] * 7

    # Le bon mot de passe est bloqué aussi, mais un autre visiteur peut se connecter.
    login = {"email": "moi@exemple.org", "password": PASSWORD}
    blocked = {**RELAY, "X-Visitor-IP": "203.0.113.7"}
    assert tamis.http.post("/v1/session", json=login, headers=blocked).status_code == 429
    other = {**RELAY, "X-Visitor-IP": "203.0.113.8"}
    assert tamis.http.post("/v1/session", json=login, headers=other).status_code == 204
    # Sans le secret, l'adresse annoncée est ignorée.
    forged = {"X-Visitor-IP": "203.0.113.7"}
    assert tamis.http.post("/v1/session", json=login, headers=forged).status_code == 204


def test_a_login_during_a_password_change_opens_nothing(
    tamis: Tamis, monkeypatch: pytest.MonkeyPatch
) -> None:
    tamis.owner()
    tamis.sql("DELETE FROM sessions")

    def slow(stored: str | None, given: str) -> bool:
        found = password_matches(stored, given)
        tamis.sql("UPDATE clients SET password_hash = %s", hash_password("un-autre-mot-de-passe"))
        return found

    monkeypatch.setattr("tamis_api.passwords.password_matches", slow)
    login = {"email": "moi@exemple.org", "password": PASSWORD}
    answer = tamis.http.post("/v1/session", json=login, headers=RELAY)
    assert answer.status_code == 401 and "set-cookie" not in answer.headers
    assert tamis.sql("SELECT count(*) FROM sessions") == [(0,)]


def test_an_ipv6_subscriber_counts_once(tamis: Tamis) -> None:
    login = {"email": "moi@exemple.org", "password": "faux-mot-de-passe"}

    def attempt(place: str) -> int:
        headers = {**RELAY, "X-Visitor-IP": place}
        return int(tamis.http.post("/v1/session", json=login, headers=headers).status_code)

    assert [attempt(f"2001:db8:1:2::{i}") for i in range(6)] == [401] * 5 + [429]
    assert attempt("2001:db8:1:3::1") == 401
    assert [attempt("::ffff:192.0.2.7"), attempt("192.0.2.7")] == [401, 401]
    # Cinq par abonné ; et les huit essais, venus de partout, comptent pour l'adresse visée.
    counted = "SELECT count(*) AS n FROM login_failures GROUP BY ip_hash ORDER BY n DESC LIMIT 2"
    assert tamis.sql(counted) == [(8,), (5,)]


def test_file_tokens_work_once_and_for_one_use(tamis: Tamis, sales: bytes) -> None:
    owner = tamis.owner()

    def token(**asked: str) -> str:
        answer = tamis.http.post("/v1/file-tokens", json=asked, headers=owner)
        assert answer.status_code == 201, answer.text
        return str(answer.json()["token"])

    upload = {"Authorization": f"Bearer {token()}"}
    assert tamis.http.get("/v1/jobs", headers=upload).status_code == 401
    sent = tamis.send(upload, sales, mode="auto")
    assert sent.status_code == 202
    assert tamis.send(upload, sales).status_code == 401
    job = sent.json()["id"]
    tamis.work()

    url = f"/v1/jobs/{job}/files"
    pdf = token(job_id=job, type="pdf")
    assert tamis.http.get(f"{url}/csv", params={"token": pdf}).status_code == 401
    assert tamis.http.get(f"{url}/pdf", params={"token": pdf}).content.startswith(b"%PDF")
    assert tamis.http.get(f"{url}/pdf", params={"token": pdf}).status_code == 401
    old = token(job_id=job, type="csv")
    tamis.sql("UPDATE file_tokens SET expires_at = now() - interval '1 second'")
    assert tamis.http.get(f"{url}/csv", params={"token": old}).status_code == 401

    stranger = tamis.send(tamis.key(), sales).json()["id"]
    asked = {"job_id": stranger, "type": "pdf"}
    assert tamis.http.post("/v1/file-tokens", json=asked, headers=owner).status_code == 404
    half = tamis.http.post("/v1/file-tokens", json={"type": "pdf"}, headers=owner)
    assert half.status_code == 422


def test_requests_per_minute(tamis: Tamis, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("time.time", lambda: 1_000_030.0)
    awa, koffi = tamis.key("Awa"), tamis.key("Koffi")
    codes = [tamis.http.get("/v1/me", headers=awa).status_code for _ in range(62)]
    assert codes == [200] * 60 + [429] * 2
    assert tamis.http.get("/v1/me", headers=koffi).status_code == 200


def test_a_client_has_sixty_requests_per_minute(
    tamis: Tamis, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("tamis_api.security.time.time", lambda: 6000.0)
    awa, binta = tamis.key(), tamis.key("Binta")
    codes = [tamis.http.get("/v1/me", headers=awa).status_code for _ in range(61)]
    assert codes == [200] * 60 + [429]
    assert tamis.http.get("/v1/me", headers=binta).status_code == 200


def test_rate_limiter_starts_again_each_minute(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [600.0]
    monkeypatch.setattr("time.time", lambda: now[0])
    limiter = RateLimiter(2)
    assert [limiter.wait_seconds("a") for _ in range(3)] == [0, 0, 60]
    now[0] = 645.0
    assert limiter.wait_seconds("a") == 15
    now[0] = 660.0
    assert limiter.wait_seconds("a") == 0


def test_only_our_site_may_call_from_a_browser(tamis: Tamis) -> None:
    ask = {"Access-Control-Request-Method": "POST"}
    ours = tamis.http.options("/v1/jobs", headers={"Origin": "https://site.exemple", **ask})
    assert ours.headers["access-control-allow-origin"] == "https://site.exemple"
    other = tamis.http.options("/v1/jobs", headers={"Origin": "https://autre.exemple", **ask})
    assert "access-control-allow-origin" not in other.headers


def test_failures_say_nothing_technical(tamis: Tamis, monkeypatch: pytest.MonkeyPatch) -> None:
    awa, logs = tamis.key(), io.StringIO()
    monkeypatch.setattr(logging.getLogger("tamis").handlers[0], "stream", logs)

    def broken(*_: object) -> None:
        raise ValueError("valeur secrète du fichier")

    monkeypatch.setattr("tamis_api.jobs._read_cursor", broken)
    answer = tamis.http.get("/v1/jobs?cursor=x", headers=awa)
    assert (answer.status_code, code(answer)) == (500, "internal")
    assert "secrète" not in answer.text
    assert answer.headers["x-request-id"] in logs.getvalue() and "ValueError" in logs.getvalue()
    assert "secrète" not in logs.getvalue()
    assert awa["Authorization"][7:] not in logs.getvalue()


@pytest.mark.parametrize("length", [10, 49])
def test_owner_commands_create_and_revoke_a_key(
    tamis: Tamis,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    length: int,
) -> None:
    def run(*words: str) -> int:
        monkeypatch.setattr("sys.argv", ["tamis-admin", *words])
        return admin.main()

    monkeypatch.setenv("DATABASE_URL_MIGRATION", tamis.url)
    other = tamis.key("Autre")
    assert run("cle", "Awa", "--quota", "5") == 0
    key = capsys.readouterr().out.split()[-1]
    headers = {"Authorization": f"Bearer {key}"}
    assert tamis.http.get("/v1/me", headers=headers).json()["daily_quota"] == 5

    assert run("revoquer", key[:9]) == 1  # trop court : pourrait viser une autre clé
    assert run("revoquer", key[:length]) == 0
    assert tamis.http.get("/v1/me", headers=headers).status_code == 401
    assert tamis.http.get("/v1/me", headers=other).status_code == 200
