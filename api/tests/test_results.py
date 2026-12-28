"""Questions, comparaison et partage d'un résultat ; demandes de clé."""

import json
import re
from collections.abc import Callable
from typing import Any

import pytest
from helpers import RELAY, Tamis
from tamis_api.assistant import Assistant
from test_helpdesk import Fake

ROOT_CHOICE = {"connu": True, "mesure": "m2", "regroupement": "d1", "ordre": "max"}


_done: dict[bytes, dict[str, bytes]] = {}


def analyse(tamis: Tamis, headers: dict[str, str], content: bytes, **fields: str) -> str:
    """Une vraie analyse par fichier ; ses résultats resservent aux tests suivants."""
    answer = tamis.send(headers, content, mode="auto", **fields)
    assert answer.status_code == 202, answer.text
    job = str(answer.json()["id"])
    folder = tamis.folder / "jobs" / job
    if content not in _done:
        tamis.work()
        _done[content] = {f.name: f.read_bytes() for f in folder.glob("*.json")}
    else:
        for name, kept in _done[content].items():
            (folder / name).write_bytes(kept)
        tamis.sql("UPDATE jobs SET status = 'completed' WHERE id = %s", job)
    assert tamis.http.get(f"/v1/jobs/{job}", headers=headers).json()["status"] == "completed"
    return job


def think(tamis: Tamis, reply: Any) -> Fake:
    services, fake = tamis.app.state.services, Fake(reply)
    services.helper = Assistant(fake, services.settings, services.database)  # type: ignore[arg-type]
    return fake


@pytest.fixture
def ask(tamis: Tamis, sales: bytes) -> Callable[..., Any]:
    awa = tamis.key()
    jobs: dict[str, str] = {}

    def send(question: str, ai: str = "true") -> Any:
        if ai not in jobs:
            jobs[ai] = analyse(tamis, awa, sales, ai=ai)
        path = f"/v1/jobs/{jobs[ai]}/questions"
        return tamis.http.post(path, headers=awa, json={"question": question})

    return send


# --- Questions ---


def test_the_code_answers_alone(tamis: Tamis, ask: Callable[..., Any]) -> None:
    fake = think(tamis, ROOT_CHOICE)
    found = ask("Quelle ville a le plus gros montant ?").json()
    assert (found["status"], found["ai"], found["by"]) == ("answered", False, "d1")
    assert "Korhogo arrive en tête" in found["answer"]
    assert found["items"][0]["label"] == "Korhogo"
    assert found["basis"].startswith("Calculé sur 241 lignes")
    assert not fake.questions


def test_the_ai_only_chooses(tamis: Tamis, ask: Callable[..., Any]) -> None:
    fake = think(tamis, ROOT_CHOICE)
    found = ask("Où ça cartonne, à part Bouaké ?").json()
    assert (found["status"], found["ai"]) == ("answered", True)
    [question] = fake.questions
    sent = json.loads(question.content)
    assert sent["question"] == "Où ça cartonne, à part [une valeur de Ville] ?"
    assert [m["nom"] for m in sent["mesures"]] == ["Nombre de lignes", "Montant"]
    # Ni chiffre du fichier, ni catégorie, ni colonne personnelle.
    assert not re.search(r"Bouak|Abidjan|Korhogo|\d{3}|phone", question.content)


@pytest.mark.parametrize(
    "reply",
    [
        {**ROOT_CHOICE, "connu": False}, {**ROOT_CHOICE, "mesure": "m99"},
        {**ROOT_CHOICE, "regroupement": "d99"}, {**ROOT_CHOICE, "ordre": "autre"}, "texte",
    ],
)  # fmt: skip
def test_a_doubtful_choice_gives_no_figure(
    tamis: Tamis, ask: Callable[..., Any], reply: Any
) -> None:
    think(tamis, reply)
    found = ask("Où ça cartonne ?").json()
    assert (found["status"], found["items"]) == ("unknown", [])
    assert len(found["suggestions"]) >= 3


def test_without_ai_nothing_leaves(tamis: Tamis, ask: Callable[..., Any]) -> None:
    fake = think(tamis, ROOT_CHOICE)
    assert ask("Où ça cartonne ?", ai="false").json()["status"] == "unknown"
    assert ask("Pourquoi Bouaké recule ?").json()["status"] == "unknown"
    assert not fake.questions


def test_the_ai_is_rationed(tamis: Tamis, ask: Callable[..., Any]) -> None:
    fake = think(tamis, ROOT_CHOICE)
    states = [ask("Où ça cartonne ?").json()["status"] for _ in range(21)]
    assert states == ["answered"] * 20 + ["unknown"]
    assert len(fake.questions) == 20


def test_questions_on_the_demo(tamis: Tamis) -> None:
    asked = {"question": "Quelle ville vend le plus ?"}
    found = tamis.http.post("/v1/demo/questions", json=asked, headers=RELAY).json()
    assert "Abidjan arrive en tête" in found["answer"]
    assert tamis.http.post("/v1/demo/questions", json=asked).status_code == 404


def test_bad_questions(ask: Callable[..., Any]) -> None:
    for question in ("", " ", "x" * 301):
        assert ask(question).status_code == 422


# --- Comparaison ---


def test_compare_two_jobs(tamis: Tamis, sales: bytes) -> None:
    awa, ben = tamis.key(), tamis.key("Ben")
    first = analyse(tamis, awa, sales)
    second = analyse(tamis, awa, sales.replace(b";1", b";2"))
    other = analyse(tamis, ben, sales)

    def compare(job: str, before: str) -> Any:
        return tamis.http.post(f"/v1/jobs/{job}/compare", headers=awa, json={"before": before})

    found = compare(second, first).json()
    amount = next(m for m in found["measures"] if m["label"] == "Montant")
    assert amount["after"] > amount["before"]
    assert any("se recouvrent" in w for w in found["warnings"])
    assert compare(first, first).status_code == 422
    assert compare(first, other).status_code == 404
    assert compare(other, first).status_code == 404


# --- Partage ---


def open_link(tamis: Tamis, url: str) -> Any:
    return tamis.http.post("/v1/shared", headers=RELAY, json={"token": url.split("#")[1]})


def test_a_shared_link(tamis: Tamis, sales: bytes) -> None:
    awa, ben = tamis.key(), tamis.key("Ben")
    job = analyse(tamis, awa, sales)
    path = f"/v1/jobs/{job}/share"
    assert tamis.http.get(path, headers=awa).json() is None
    made = tamis.http.post(path, headers=awa, json={"days": 1})
    assert made.status_code == 201
    url = made.json()["url"]
    assert re.fullmatch(r"https://site\.exemple/partage#partage_[\w-]{43}", url)
    # Le jeton n'est gardé nulle part en clair, et n'est plus jamais montré.
    assert "url" not in tamis.http.get(path, headers=awa).json()
    assert url.split("#")[1] not in str(tamis.sql("SELECT * FROM shares"))

    seen = open_link(tamis, url)
    assert seen.status_code == 200
    assert set(seen.json()) == {"name", "expires_at", "result", "cube", "comments"}
    assert "07 01 02" not in seen.text  # la colonne personnelle ne sort pas
    # Ni les lignes, ni les longues listes : seulement ce que le tableau de bord montrait.
    assert "rows" not in seen.json()["cube"]
    assert not any(part["wide"] for part in seen.json()["cube"]["shares"])

    # Un ami ne voit pas, ne remplace pas et ne coupe pas le lien d'un autre.
    for method in ("GET", "POST", "DELETE"):
        body = {"json": {}} if method == "POST" else {}
        assert tamis.http.request(method, path, headers=ben, **body).status_code == 404

    newer = tamis.http.post(path, headers=awa, json={}).json()["url"]
    assert open_link(tamis, url).status_code == 404
    assert open_link(tamis, newer).status_code == 200
    assert tamis.http.delete(path, headers=awa).status_code == 204
    assert open_link(tamis, newer).status_code == 404


def test_a_shared_link_quotes_no_personal_value(tamis: Tamis, sales: bytes) -> None:
    """Une correction d'écritures cite la valeur choisie : elle ne doit pas sortir par le lien."""
    names = ("Awa Traoré", "Koffi Yao", "Mariam Bamba")
    lines = sales.decode().splitlines()
    rows = [f"{line};{names[i % 3]}" for i, line in enumerate(lines[1:])]
    rows[3] = rows[3].replace("Awa Traoré", "awa traore")
    content = "\n".join([lines[0] + ";Nom du client", *rows]).encode()
    awa = tamis.key()
    job = analyse(tamis, awa, content)
    private = tamis.http.get(f"/v1/jobs/{job}/result", headers=awa).text
    assert "traor" not in private.lower() and '"sha256"' in private  # rapport compris
    url = tamis.http.post(f"/v1/jobs/{job}/share", headers=awa, json={}).json()["url"]
    seen = open_link(tamis, url)
    assert "traor" not in seen.text.lower() and "sha256" not in seen.text
    # Les villes ne sont pas personnelles : le propriétaire voit la valeur, pas le lien.
    assert "par « Bouaké »" in private and "par « Bouaké »" not in seen.text
    titles = [e["title"] for e in seen.json()["result"]["corrections"]["journal"]]
    assert "Réunir des écritures proches dans « Nom du client »" in titles


def test_a_link_ends_with_the_job(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    job = analyse(tamis, awa, sales)
    path = f"/v1/jobs/{job}/share"

    def share(days: int = 7) -> Any:
        return tamis.http.post(path, headers=awa, json={"days": days}).json()

    tamis.sql("UPDATE jobs SET expires_at = now() + interval '2 days'")
    until = tamis.http.get(f"/v1/jobs/{job}", headers=awa).json()["expires_at"]
    assert share()["expires_at"] == until
    assert share()["expires_at"] == until  # aussi quand le lien est remplacé
    assert share(1)["expires_at"] < until

    url = share()["url"]
    tamis.sql("UPDATE shares SET expires_at = now()")
    assert open_link(tamis, url).status_code == 404
    url = share()["url"]
    tamis.sql("UPDATE clients SET revoked_at = now()")
    assert open_link(tamis, url).status_code == 404
    tamis.sql("DELETE FROM jobs")
    assert tamis.sql("SELECT count(*) FROM shares") == [(0,)]


@pytest.mark.parametrize("token", ["", "partage_", "partage_" + "a" * 43, "tamis_" + "a" * 43])
def test_false_links(tamis: Tamis, token: str) -> None:
    body = {"token": token}
    assert tamis.http.post("/v1/shared", headers=RELAY, json=body).status_code == 404
    assert tamis.http.post("/v1/shared", json=body).status_code == 404


def test_a_link_opens_nothing_else(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    job = analyse(tamis, awa, sales)
    url = tamis.http.post(f"/v1/jobs/{job}/share", headers=awa, json={}).json()["url"]
    bearer = {"Authorization": f"Bearer {url.split('#')[1]}"}
    for path in ("/v1/jobs", f"/v1/jobs/{job}/files/csv"):
        assert tamis.http.get(path, headers=bearer).status_code == 401
    assert (
        tamis.http.post(f"/v1/jobs/{job}/share", headers=awa, json={"days": 30}).status_code == 422
    )


# --- Demandes de clé ---

ASKED = {
    "name": "Awa", "email": "Awa@Exemple.org", "reason": "Analyser les ventes de ma boutique.",
    "consent": True,
}  # fmt: skip


def request_key(tamis: Tamis, address: str = "1.1.1.1", **changes: Any) -> int:
    headers = {**RELAY, "X-Visitor-IP": address}
    answer = tamis.http.post("/v1/key-requests", headers=headers, json={**ASKED, **changes})
    return int(answer.status_code)


def test_a_request_reaches_the_owner(tamis: Tamis) -> None:
    owner, awa = tamis.owner(), tamis.key()
    assert request_key(tamis) == 202
    assert request_key(tamis, "2.2.2.2", name="Autre") == 202  # même e-mail : rien ne change
    [found] = tamis.http.get("/v1/key-requests", headers=owner).json()
    assert (found["name"], found["email"]) == ("Awa", "awa@exemple.org")
    path = f"/v1/key-requests/{found['id']}"
    assert tamis.http.get("/v1/key-requests", headers=awa).status_code == 403
    assert tamis.http.delete(path, headers=awa).status_code == 403
    assert tamis.http.delete(path, headers=owner).status_code == 204
    assert tamis.http.delete(path, headers=owner).status_code == 404
    assert tamis.http.get("/v1/key-requests", headers=owner).json() == []


def test_robots_and_abuse(tamis: Tamis) -> None:
    assert request_key(tamis, website="https://pub.exemple") == 202
    assert tamis.sql("SELECT count(*) FROM key_requests") == [(0,)]
    assert tamis.http.post("/v1/key-requests", json=ASKED).status_code == 404
    codes = [request_key(tamis, "3.3.3.3", email=f"a{i}@b.co") for i in range(4)]
    assert codes == [202, 202, 202, 429]
    tamis.sql(
        "INSERT INTO key_requests (name, email, reason)"
        " SELECT 'x', n || '@x.co', 'x' FROM generate_series(1, 97) n"
    )
    assert request_key(tamis, "4.4.4.4") == 429


@pytest.mark.parametrize(
    "changes",
    [
        {"consent": False}, {"name": " "}, {"email": "awa"}, {"email": "a@b.co\nBcc: c@d.co"},
        {"reason": "test"}, {"reason": "x" * 501}, {"autre": 1},
    ],
)  # fmt: skip
def test_bad_requests(tamis: Tamis, changes: dict[str, Any]) -> None:
    assert request_key(tamis, **changes) == 422


def test_old_links_and_requests_are_purged(start: Callable[..., Tamis], sales: bytes) -> None:
    tamis = start(maintenance_token="jeton")  # noqa: S106
    awa = tamis.key()
    for i in range(2):
        job = analyse(tamis, awa, sales + b"\n" * i)
        tamis.http.post(f"/v1/jobs/{job}/share", headers=awa, json={})
        request_key(tamis, email=f"a{i}@b.co")
    tamis.sql("UPDATE shares SET expires_at = now() WHERE job_id = %s", job)
    tamis.sql(
        "UPDATE key_requests SET created_at = now() - interval '61 days' WHERE email = 'a0@b.co'"
    )
    done = tamis.http.post("/v1/maintenance/purge", headers={"Authorization": "Bearer jeton"})
    assert done.json()["rows"] == 2
    assert tamis.sql("SELECT email FROM key_requests") == [("a1@b.co",)]
    assert tamis.sql("SELECT count(*) FROM shares") == [(1,)]
