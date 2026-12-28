"""Tableau de bord : des totaux justes, réservés au propriétaire, et des annonces datées."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from helpers import RELAY, Tamis

REQUEST = {"name": "Awa", "email": "awa@exemple.org", "reason": "Mes ventes", "consent": True}


def see(tamis: Tamis, owner: dict[str, str], days: int = 7) -> dict[str, Any]:
    answer = tamis.http.get("/v1/overview", params={"days": days}, headers=owner)
    assert answer.status_code == 200, answer.text
    return dict(answer.json())


def test_an_empty_site(tamis: Tamis) -> None:
    seen = see(tamis, tamis.owner())
    assert (len(seen["daily"]), seen["previous"]) == (7, [])
    assert seen["owner"]["created_at"] <= seen["owner"]["connected_at"]
    assert seen["visits"] == {"now": 0, "before": None}  # rien avant : rien à comparer
    assert seen["funnel"] == {"visits": 0, "asked": 0, "granted": 0, "active": 0}
    assert seen["health"] == {"completed": 0, "failed": 0, "waiting": 0, "seconds": None}


def test_figures(tamis: Tamis, sales: bytes) -> None:
    owner = tamis.owner()
    awa = tamis.key()
    for address in ("1.1.1.1", "2.2.2.2"):
        tamis.http.post("/v1/visits", headers={**RELAY, "X-Visitor-IP": address})
    for _ in range(2):  # la même demande ne compte qu'une fois
        sent = tamis.http.post("/v1/key-requests", headers=RELAY, json=REQUEST)
        assert sent.status_code == 202, sent.text
    tamis.send(awa, sales, mode="auto")
    tamis.send(owner, sales, mode="auto")
    tamis.work()
    seen = see(tamis, owner)
    assert (seen["visits"]["now"], seen["jobs"]["now"], seen["own_jobs"]) == (2, 1, 1)
    assert seen["funnel"] == {"visits": 2, "asked": 1, "granted": 1, "active": 1}
    assert seen["todo"] == {"key_requests": 1, "messages": 0, "errors": 0, "questions": 0}
    assert seen["health"]["completed"] == 2
    assert seen["health"]["seconds"] > 0
    assert seen["daily"][-1]["visits"] == 2

    # Traitée puis effacée, la demande reste comptée.
    [request] = tamis.http.get("/v1/key-requests", headers=owner).json()
    tamis.http.delete(f"/v1/key-requests/{request['id']}", headers=owner)
    seen = see(tamis, owner)
    assert (seen["todo"]["key_requests"], seen["funnel"]["asked"]) == (0, 1)
    # Aucun nom, aucune adresse, aucun fichier.
    assert not any(word in str(seen) for word in ("Awa", "awa@", "ventes"))


def test_the_period_before(tamis: Tamis) -> None:
    owner = tamis.owner()
    tamis.sql(
        "INSERT INTO visits_daily (day, visits)"
        " SELECT (now() AT TIME ZONE 'UTC')::date - n, 10 + n FROM generate_series(0, 20) n"
    )
    week = see(tamis, owner)
    assert week["visits"] == {"now": sum(range(10, 17)), "before": sum(range(17, 24))}
    # Les jours des deux périodes se suivent, et leur somme est celle des totaux.
    assert [day["visits"] for day in week["previous"]] == list(range(23, 16, -1))
    assert week["previous"][-1]["day"] < week["daily"][0]["day"]
    assert see(tamis, owner, 30)["previous"] == []
    assert see(tamis, owner, 30)["visits"] == {"now": sum(range(10, 31)), "before": None}
    assert tamis.http.get("/v1/overview?days=8", headers=owner).status_code == 422


def test_where_visits_come_from(tamis: Tamis) -> None:
    owner = tamis.owner()

    def visit(address: str, body: dict[str, str] | None = None) -> int:
        headers = {**RELAY, "X-Visitor-IP": address}
        return int(tamis.http.post("/v1/visits", headers=headers, json=body).status_code)

    assert (see(tamis, owner)["sources"], see(tamis, owner)["sources_since"]) == ([], None)
    for n, source in enumerate(("whatsapp", "whatsapp", "linkedin")):
        assert visit(f"1.1.1.{n}", {"source": source}) == 204
    assert visit("1.1.1.1", {"source": "search"}) == 204  # déjà venu : la première origine reste
    assert visit("2.2.2.2") == 204  # une page ouverte avant la mise à jour n'envoie rien
    # Une adresse ne peut pas passer pour une origine.
    assert visit("3.3.3.3", {"source": "https://exemple.org/page"}) == 422
    seen = see(tamis, owner)
    assert seen["sources"] == [
        {"source": "whatsapp", "visits": 2}, {"source": "direct", "visits": 1},
        {"source": "linkedin", "visits": 1},
    ]  # fmt: skip
    assert seen["sources_since"] == seen["daily"][-1]["day"]
    assert seen["visits"]["now"] == 4


def test_only_for_the_owner(tamis: Tamis) -> None:
    awa = tamis.key()
    for path in ("/v1/overview", "/v1/announcements"):
        assert tamis.http.get(path, headers=awa).status_code == 403
        assert tamis.http.get(path).status_code == 401
    assert tamis.http.get("/v1/announcements/current", headers=awa).status_code == 404


def announce(tamis: Tamis, owner: dict[str, str], **fields: Any) -> Any:
    now = datetime.now(UTC)
    sent = {"text": "Pause lundi soir", "ends_at": now + timedelta(days=2), **fields}
    sent = {k: v.isoformat() if isinstance(v, datetime) else v for k, v in sent.items()}
    return tamis.http.post("/v1/announcements", json=sent, headers=owner)


def current(tamis: Tamis) -> Any:
    return tamis.http.get("/v1/announcements/current", headers=RELAY).json()


def test_an_announcement_appears_then_leaves(tamis: Tamis) -> None:
    owner, now = tamis.owner(), datetime.now(UTC)
    assert current(tamis) is None
    later = announce(tamis, owner, text="Bientôt", starts_at=now + timedelta(days=1))
    assert (later.status_code, current(tamis)) == (201, None)
    shown = announce(tamis, owner, link="/demo").json()
    assert current(tamis) == shown
    assert len(tamis.http.get("/v1/announcements", headers=owner).json()) == 2

    tamis.sql("UPDATE announcements SET starts_at = now() - interval '3 days',"
              " ends_at = now() - interval '1 second' WHERE text = 'Pause lundi soir'")  # fmt: skip
    assert current(tamis) is None
    path = f"/v1/announcements/{later.json()['id']}"
    assert tamis.http.delete(path, headers=owner).status_code == 204
    assert tamis.http.delete(path, headers=owner).status_code == 404


@pytest.mark.parametrize(
    "bad",
    [
        {"text": ""}, {"text": "x" * 161}, {"link": "javascript:alert(1)"},
        {"link": "//autre.site"}, {"link": "/\\autre.site"}, {"link": "http://autre.site"},
        {"ends_at": datetime(2020, 1, 1, tzinfo=UTC)}, {"ends_at": "2030-01-01T10:00:00"},
        {"ends_at": datetime.now(UTC) + timedelta(days=100)},
    ],
)  # fmt: skip
def test_refused_announcements(tamis: Tamis, bad: dict[str, Any]) -> None:
    assert announce(tamis, tamis.owner(), **bad).status_code == 422
