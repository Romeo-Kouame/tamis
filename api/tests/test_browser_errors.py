"""Erreurs du navigateur : le propriétaire les voit, sans rien apprendre sur le visiteur."""

import pytest
from helpers import RELAY, Tamis
from tamis_api.browser_errors import mask

SENT = {
    "message": "TypeError: Cannot read properties of undefined (reading 'title')",
    "place": "CadreGraphique", "page": "/analyses/[id]", "browser": "Chrome 143, Android",
}  # fmt: skip


def post(tamis: Tamis, address: str = "1.1.1.1", **changes: object) -> int:
    headers = {**RELAY, "X-Visitor-IP": address}
    sent = tamis.http.post("/v1/browser-errors", headers=headers, json={**SENT, **changes})
    return int(sent.status_code)


def test_the_same_error_is_kept_once(tamis: Tamis) -> None:
    owner, awa = tamis.owner(), tamis.key()
    assert [post(tamis), post(tamis, browser="Safari 26, iPhone"), post(tamis, page="/demo")] == [
        202, 202, 202,
    ]  # fmt: skip
    found = tamis.http.get("/v1/browser-errors", headers=owner).json()
    assert sorted((e["page"], e["times"], e["browser"]) for e in found) == [
        ("/analyses/[id]", 2, "Safari 26, iPhone"), ("/demo", 1, "Chrome 143, Android"),
    ]  # fmt: skip
    path = f"/v1/browser-errors/{found[0]['id']}"
    assert tamis.http.get("/v1/browser-errors", headers=awa).status_code == 403
    assert tamis.http.get("/v1/browser-errors").status_code == 401
    assert tamis.http.delete(path, headers=awa).status_code == 403
    assert tamis.http.delete(path, headers=owner).status_code == 204
    assert tamis.http.delete(path, headers=owner).status_code == 404
    # Rien, en base, ne permet de remonter au visiteur.
    assert "1.1.1.1" not in str(tamis.sql("SELECT * FROM browser_errors"))


def test_reports_resist_abuse(tamis: Tamis) -> None:
    assert tamis.http.post("/v1/browser-errors", json=SENT).status_code == 404  # hors du relais
    for bad in ({"page": "/analyses/A%20B"}, {"place": "a b"}, {"message": ""}, {"ip": "1.1.1.1"},
                {"message": "x" * 1001}, {"browser": "<script>"}):  # fmt: skip
        assert post(tamis, **bad) == 422, bad
    assert [post(tamis, "2.2.2.2") for _ in range(21)] == [202] * 20 + [429]
    tamis.sql(
        "INSERT INTO browser_errors (fingerprint, message, place, page, browser)"
        " SELECT sha256(n::text::bytea), 'x', '', '/', '' FROM generate_series(1, 199) n"
    )
    assert post(tamis, message="Une de trop") == 202
    assert post(tamis) == 202  # déjà connue : elle compte toujours
    assert tamis.sql("SELECT count(*), max(times) FROM browser_errors") == [(200, 21)]


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Cannot read 'title' of undefined", "Cannot read 'title' of undefined"),
        ("Invalid time value: 'Awa Koné, 07 01 02 03'", "Invalid time value: '…'"),
        ("Bad cell 07 01 02 03 04 in « Loyer payé »", "Bad cell … in «…»"),
        ("Failed https://x.test/partage#secret now", "Failed … now"),
        ("No user awa@exemple.org\n  here", "No user … here"),
        ("Error 404 at 12:3", "Error 404 at 12:3"),
    ],
)
def test_what_a_visitor_typed_is_masked(message: str, expected: str) -> None:
    assert mask(message) == expected
