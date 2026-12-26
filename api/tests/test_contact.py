"""Page Contact, inscription aux nouvelles et désinscription."""

from typing import Any

import pytest
from helpers import RELAY, Tamis

SENT = {
    "name": "Awa", "email": "Awa@Exemple.org", "body": "Votre démo est claire, bravo.",
    "consent": True,
}  # fmt: skip


def post(tamis: Tamis, path: str, body: dict[str, Any], address: str = "1.1.1.1") -> int:
    headers = {**RELAY, "X-Visitor-IP": address}
    return int(tamis.http.post(f"/v1/{path}", headers=headers, json=body).status_code)


def test_a_message_reaches_only_the_owner(tamis: Tamis) -> None:
    owner, awa = tamis.owner(), tamis.key()
    assert post(tamis, "messages", SENT) == 202
    [found] = tamis.http.get("/v1/messages", headers=owner).json()
    assert (found["name"], found["email"], found["body"]) == (
        "Awa", "awa@exemple.org", SENT["body"],
    )  # fmt: skip
    path = f"/v1/messages/{found['id']}"
    assert tamis.http.get("/v1/messages", headers=awa).status_code == 403
    assert tamis.http.delete(path, headers=awa).status_code == 403
    assert tamis.http.get("/v1/messages").status_code == 401
    assert tamis.http.delete(path, headers=owner).status_code == 204
    assert tamis.http.delete(path, headers=owner).status_code == 404


def test_messages_resist_robots_and_abuse(tamis: Tamis) -> None:
    assert post(tamis, "messages", {**SENT, "website": "https://pub.exemple"}) == 202
    assert tamis.sql("SELECT count(*) FROM messages") == [(0,)]
    assert tamis.http.post("/v1/messages", json=SENT).status_code == 404  # hors du relais
    assert [post(tamis, "messages", SENT, "3.3.3.3") for _ in range(4)] == [202, 202, 202, 429]
    tamis.sql(
        "INSERT INTO messages (name, email, body) SELECT 'x', 'x@x.co', 'x'"
        " FROM generate_series(1, 197)"
    )
    assert post(tamis, "messages", SENT, "4.4.4.4") == 429


@pytest.mark.parametrize(
    "changes",
    [
        {"consent": False}, {"name": " "}, {"email": "awa"}, {"email": "a@b.co\nBcc: c@d.co"},
        {"body": "court"}, {"body": "x" * 2001}, {"autre": 1},
    ],
)  # fmt: skip
def test_bad_messages(tamis: Tamis, changes: dict[str, Any]) -> None:
    assert post(tamis, "messages", {**SENT, **changes}) == 422


def test_subscribing_then_leaving(tamis: Tamis) -> None:
    owner, awa = tamis.owner(), tamis.key()
    asked = {"email": "Awa@Exemple.org", "consent": True}
    # Déjà inscrite ou non : la réponse est la même.
    assert [post(tamis, "subscribers", asked) for _ in range(2)] == [202, 202]
    [found] = tamis.http.get("/v1/subscribers", headers=owner).json()
    assert found["email"] == "awa@exemple.org"
    assert tamis.http.get("/v1/subscribers", headers=awa).status_code == 403
    assert post(tamis, "unsubscribe", {"email": "inconnue@exemple.org"}) == 202
    assert post(tamis, "unsubscribe", {"email": "AWA@exemple.org"}) == 202
    assert tamis.http.get("/v1/subscribers", headers=owner).json() == []


def test_subscriptions_are_checked(tamis: Tamis) -> None:
    asked = {"email": "awa@exemple.org", "consent": True}
    assert post(tamis, "subscribers", {**asked, "website": "x"}) == 202
    assert tamis.sql("SELECT count(*) FROM subscribers") == [(0,)]
    assert post(tamis, "subscribers", {**asked, "consent": False}) == 422
    assert post(tamis, "subscribers", {**asked, "email": "awa"}) == 422
    assert tamis.http.post("/v1/subscribers", json=asked).status_code == 404
    assert tamis.http.post("/v1/unsubscribe", json={"email": "a@b.co"}).status_code == 404
    codes = [post(tamis, "subscribers", asked, "5.5.5.5") for _ in range(7)]
    assert codes == [202] * 6 + [429]


def test_an_error_names_its_field(tamis: Tamis) -> None:
    """« body » est ici un champ du formulaire, pas seulement le corps de la requête."""
    answer = tamis.http.post("/v1/messages", headers=RELAY, json=SENT | {"body": "court"})
    assert [f["field"] for f in answer.json()["error"]["fields"]] == ["body"]
