"""Le compteur de l'accueil dit vrai, et ne garde pas les adresses."""

from collections.abc import Callable

from helpers import RELAY, Tamis


def visit(tamis: Tamis, address: str) -> None:
    headers = {**RELAY, "X-Visitor-IP": address}
    assert tamis.http.post("/v1/visits", headers=headers).status_code == 204


def total(tamis: Tamis) -> int:
    return int(tamis.http.get("/v1/visits", headers=RELAY).json()["total"])


def test_one_visit_per_person_and_per_day(start: Callable[..., Tamis]) -> None:
    tamis = start(maintenance_token="jeton")  # noqa: S106
    assert tamis.http.get("/v1/visits", headers=RELAY).json() == {"total": 0, "since": None}
    for address in ("1.1.1.1", "1.1.1.1", "2.2.2.2"):
        visit(tamis, address)
    assert total(tamis) == 2
    assert "1.1.1.1" not in str(tamis.sql("SELECT * FROM visitors"))

    tamis.sql("UPDATE visitors SET day = day - 1")
    tamis.sql("UPDATE visits_daily SET day = day - 1")
    visit(tamis, "1.1.1.1")
    assert total(tamis) == 3
    # La purge efface les empreintes de la veille, pas le total.
    purged = tamis.http.post("/v1/maintenance/purge", headers={"Authorization": "Bearer jeton"})
    assert purged.json()["rows"] == 2
    assert tamis.sql("SELECT count(*) FROM visitors") == [(1,)]
    assert total(tamis) == 3


def test_only_the_site_can_count(tamis: Tamis) -> None:
    assert tamis.http.post("/v1/visits").status_code == 404
    assert tamis.http.get("/v1/visits").status_code == 404
    assert total(tamis) == 0


def test_only_the_owner_gets_a_marked_device(tamis: Tamis) -> None:
    """Le site ne transmet pas les visites d'un appareil marqué, même déconnecté."""
    owner = tamis.owner()
    cookie = tamis.http.get("/v1/me", headers=owner).headers["set-cookie"]
    assert cookie.startswith("tamis_proprietaire=1;")
    assert "HttpOnly" in cookie and "SameSite=strict" in cookie
    tamis.http.cookies.clear()
    assert "tamis_proprietaire" not in str(tamis.http.delete("/v1/session", headers=owner).headers)
    assert "set-cookie" not in tamis.http.get("/v1/me", headers=tamis.key()).headers
