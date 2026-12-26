"""Décision notée en décembre, mesurée avec les fichiers suivants, puis oubliée à la demande."""

import json
import random
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from helpers import Tamis
from test_purge import TOKEN, purge

PATH = "/v1/followups"


def file(start: date, days: int, soap: int, *, other: bool = False) -> bytes:
    r = random.Random(f"{start}{soap}")
    lines = ["Date;Ville;Produit;Marge"]
    for _ in range(400):
        product = r.choice(["Savon", "Riz", "Café"])
        margin = r.gauss(soap if product == "Savon" else 7000, 3500)
        day = start + timedelta(r.randrange(days))
        lines.append(f"{day:%d/%m/%Y};{r.choice(['Abidjan', 'Bouaké'])};{product};{margin:.0f}")
    text = "\n".join(lines) + "\n"
    return (text.replace("Produit", "Rayon") if other else text).encode()


def analysis(tamis: Tamis, who: dict[str, str], content: bytes) -> str:
    job: str = tamis.send(who, content, mode="auto", name="ventes.csv").json()["id"]
    tamis.work()
    assert tamis.http.get(f"/v1/jobs/{job}", headers=who).json()["status"] == "completed"
    return job


def soap(tamis: Tamis, who: dict[str, str], job: str) -> dict[str, Any]:
    result = tamis.http.get(f"/v1/jobs/{job}/result", headers=who).json()
    found: dict[str, Any] = next(d for d in result["decisions"] if d["filter"]["value"] == "Savon")
    return found


def follow(tamis: Tamis, who: dict[str, str], job: str, **changes: Any) -> Any:
    content = {
        "job_id": job,
        "decision": soap(tamis, who, job)["id"],
        "note": "Prix du savon relevé de 500 FCFA",
        "since": "2026-01-01",
    }
    return tamis.http.post(PATH, json=content | changes, headers=who)


def measure(tamis: Tamis, who: dict[str, str], job: str) -> list[dict[str, Any]]:
    found = tamis.http.post(f"/v1/jobs/{job}/followups", json={}, headers=who)
    assert found.status_code == 200, found.text
    listed: list[dict[str, Any]] = found.json()
    return listed


def test_from_the_decision_to_its_effect(tamis: Tamis) -> None:
    awa = tamis.key()
    first = analysis(tamis, awa, file(date(2025, 11, 1), 61, 2000))
    assert soap(tamis, awa, first)["follow"] == 1
    made = follow(tamis, awa, first)
    assert made.status_code == 201, made.text
    kept = made.json()
    assert (kept["segment"], kept["dimension"], kept["direction"]) == ("Savon", "Produit", 1)
    assert kept["text"].startswith(("1", "2")) and kept["checks"] == []
    assert follow(tamis, awa, first).json()["error"]["code"] == "already_followed"
    assert measure(tamis, awa, first) == []  # l'analyse de départ ne se mesure pas elle-même

    # Une nouvelle analyse du même fichier ne contient rien d'après : montré, pas gardé.
    again = analysis(tamis, awa, file(date(2025, 11, 1), 61, 2000))
    [shown] = measure(tamis, awa, again)
    assert shown["checks"][-1]["state"] == "early"
    assert tamis.http.get(PATH, headers=awa).json()[0]["checks"] == []

    january = analysis(tamis, awa, file(date(2026, 1, 1), 31, 2000))
    february = analysis(tamis, awa, file(date(2026, 2, 1), 28, 9000))
    assert measure(tamis, awa, february)[0]["checks"][-1]["state"] == "better"
    # Mesuré après coup, janvier est « dernier » dans la réponse, mais rangé avant février.
    assert measure(tamis, awa, january)[0]["checks"][-1]["state"] == "stable"
    measure(tamis, awa, january)
    [listed] = tamis.http.get(PATH, headers=awa).json()
    assert [c["state"] for c in listed["checks"]] == ["stable", "better"]
    assert listed["checks"][1]["start"] == "2026-02-01"

    # Un fichier qui parle d'autre chose est ignoré.
    other = analysis(tamis, awa, file(date(2026, 3, 1), 31, 9000, other=True))
    assert measure(tamis, awa, other) == []

    # Le suivi survit à l'analyse, et disparaît quand on le demande.
    tamis.http.delete(f"/v1/jobs/{first}", headers=awa)
    assert len(tamis.http.get(PATH, headers=awa).json()) == 1
    assert tamis.http.delete(f"{PATH}/{kept['id']}", headers=awa).status_code == 204
    assert tamis.http.delete(f"{PATH}/{kept['id']}", headers=awa).status_code == 404
    assert tamis.sql("SELECT count(*) FROM followups") == [(0,)]


def test_nobody_else_sees_it(tamis: Tamis) -> None:
    awa, ben = tamis.key(), tamis.key("Ben")
    job = analysis(tamis, awa, file(date(2025, 11, 1), 61, 2000))
    kept = follow(tamis, awa, job).json()
    assert follow(tamis, awa, job, job_id=kept["id"]).status_code == 404
    decision = {"job_id": job, "decision": kept["decision"], "note": "À moi"}
    assert tamis.http.post(PATH, json=decision, headers=ben).status_code == 404
    assert tamis.http.get(PATH, headers=ben).json() == []
    assert tamis.http.delete(f"{PATH}/{kept['id']}", headers=ben).status_code == 404
    assert tamis.http.post(f"/v1/jobs/{job}/followups", json={}, headers=ben).status_code == 404
    assert tamis.http.get(PATH).status_code == 401
    # Même fichier chez Ben : le suivi d'Awa n'y apparaît pas.
    own = analysis(tamis, ben, file(date(2026, 2, 1), 28, 9000))
    assert measure(tamis, ben, own) == []


def test_a_wrong_request_is_refused(tamis: Tamis) -> None:
    awa = tamis.key()
    job = analysis(tamis, awa, file(date(2025, 11, 1), 61, 2000))
    wrong: tuple[tuple[dict[str, Any], int], ...] = (
        ({"note": "   "}, 422),
        ({"note": "a" * 501}, 422),
        ({"direction": 0}, 422),
        ({"since": "1999-12-31"}, 422),
        ({"decision": "inconnue"}, 404),
        ({"autre": 1}, 422),
    )
    for changes, status in wrong:
        assert follow(tamis, awa, job, **changes).status_code == status, changes
    assert tamis.sql("SELECT count(*) FROM followups") == [(0,)]


def test_limits_and_older_analyses(tamis: Tamis) -> None:
    awa = tamis.key()
    job = analysis(tamis, awa, file(date(2025, 11, 1), 61, 2000))
    decision = soap(tamis, awa, job)["id"]
    path = next(tamis.folder.rglob(f"{job}/result.json"))
    result = json.loads(path.read_text("utf-8"))
    old = [{k: v for k, v in d.items() if k != "follow"} for d in result["decisions"]]
    path.write_text(json.dumps(result | {"decisions": old}), "utf-8")
    asked = {"job_id": job, "decision": decision, "note": "Prix relevé"}
    assert tamis.http.post(PATH, json=asked, headers=awa).json()["error"]["code"] == "too_old"
    assert measure(tamis, awa, job) == []

    path.write_text(json.dumps(result), "utf-8")
    result["decisions"][0]["filter"]["value"] = None
    path.write_text(json.dumps(result), "utf-8")
    asked["decision"] = result["decisions"][0]["id"]
    refused = tamis.http.post(PATH, json=asked, headers=awa)
    assert (refused.status_code, refused.json()["error"]["code"]) == (422, "not_followable")

    another = analysis(tamis, awa, file(date(2025, 11, 1), 61, 2500))
    tamis.sql(
        "INSERT INTO followups (client_id, job_id, decision, title, note, since, direction, target)"
        " SELECT id, gen_random_uuid(), 'x', 'x', 'x', now(), 1, '{}' FROM clients,"
        " generate_series(1, 30)"
    )
    full = follow(tamis, awa, another)
    assert (full.status_code, full.json()["error"]["code"]) == (409, "too_many")


def test_it_is_forgotten_after_a_year_or_with_its_client(start: Callable[..., Tamis]) -> None:
    tamis = start(maintenance_token=TOKEN)
    tamis.key(), tamis.key("Ben")
    tamis.sql(
        "INSERT INTO followups (client_id, job_id, decision, title, note, since, direction, target,"
        " updated_at) SELECT id, gen_random_uuid(), 'x', 'x', 'x', now(), 1, '{}',"
        " now() - age FROM clients, unnest(ARRAY['364 days', '367 days']::interval[]) age"
    )
    assert purge(tamis)["rows"] == 2
    assert tamis.sql("SELECT count(*) FROM followups") == [(2,)]
    tamis.sql("DELETE FROM clients WHERE name = 'Ben'")
    assert tamis.sql("SELECT count(*) FROM followups") == [(1,)]
