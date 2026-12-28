"""Retours sur l'assistant : utiles au propriétaire, sans rien apprendre sur le visiteur."""

from typing import Any

import pytest
from helpers import RELAY, Tamis
from tamis_api.assistant import Helper
from test_helpdesk import ASKED, GOOD, Fake, done

PRICE = "fiche#prix"
ASK = {"question": "Peut-on imprimer le tableau ?", "reason": "unknown"}


def post(tamis: Tamis, path: str, body: dict[str, Any], address: str = "1.1.1.1") -> int:
    headers = {**RELAY, "X-Visitor-IP": address}
    return int(tamis.http.post(f"/v1/{path}", headers=headers, json=body).status_code)


def report(tamis: Tamis, owner: dict[str, str]) -> dict[str, Any]:
    answer = tamis.http.get("/v1/assistant", headers=owner)
    assert answer.status_code == 200, answer.text
    return dict(answer.json())


def test_answers_are_counted_without_the_question(tamis: Tamis) -> None:
    services = tamis.app.state.services
    for reply in (GOOD, GOOD, "SOURCES : aucune"):
        services.helper = Helper(Fake(reply), services.settings, services.database)  # type: ignore[arg-type]
        done(tamis.http.post("/v1/questions", json=ASKED, headers=RELAY))
    services.helper = None
    done(tamis.http.post("/v1/questions", json=ASKED, headers=RELAY))
    seen = report(tamis, tamis.owner())
    assert (seen["answered"], seen["unknown"], seen["passages"]) == (2, 1, 1)
    assert seen["questions"] == []


def test_votes_point_at_the_passage(tamis: Tamis) -> None:
    owner = tamis.owner()
    for useful in (True, False, False):
        assert post(tamis, "votes", {"useful": useful, "passage": PRICE}) == 204
    assert post(tamis, "votes", {"useful": True, "passage": "conditions#limites"}) == 204
    seen = report(tamis, owner)
    assert (seen["useful"], seen["useless"]) == (2, 2)
    assert seen["weak"] == [{"title": "Prix", "place": "Tamis en bref", "useful": 1, "useless": 2}]
    # Rien d'autre que des noms de passages n'entre dans la table.
    assert post(tamis, "votes", {"useful": True, "passage": "Awa a demandé le prix"}) == 422
    assert post(tamis, "votes", {"useful": True, "passage": PRICE, "question": "x"}) == 422


def test_a_question_is_sent_on_purpose(tamis: Tamis) -> None:
    owner, awa = tamis.owner(), tamis.key()
    assert post(tamis, "open-questions", ASK) == 202
    again = {**ASK, "question": "peut-on imprimer le tableau ?"}
    assert post(tamis, "open-questions", again) == 202  # déjà connue
    [question] = report(tamis, owner)["questions"]
    assert (question["question"], question["reason"]) == (ASK["question"], "unknown")
    assert tamis.http.get("/v1/overview", headers=owner).json()["todo"]["questions"] == 1
    path = f"/v1/open-questions/{question['id']}"
    assert tamis.http.get("/v1/assistant", headers=awa).status_code == 403
    assert tamis.http.get("/v1/assistant").status_code == 401
    assert tamis.http.delete(path, headers=awa).status_code == 403
    assert tamis.http.delete(path, headers=owner).status_code == 204
    assert tamis.http.delete(path, headers=owner).status_code == 404


@pytest.mark.parametrize(
    ("typed", "kept"),
    [
        ("Écrivez-moi à awa@exemple.org svp", "Écrivez-moi à … svp"),
        ("Appelez le +225 07 01 02 03 04", "Appelez le …"),
        ("Et https://x.test/partage#secret ?", "Et … ?"),
        ("Un fichier de 20 000 lignes passe-t-il ?", "Un fichier de 20 000 lignes passe-t-il ?"),
    ],
)
def test_who_asked_is_masked(tamis: Tamis, typed: str, kept: str) -> None:
    assert post(tamis, "open-questions", {"question": typed, "reason": "useless"}) == 202
    assert tamis.sql("SELECT question FROM open_questions") == [(kept,)]


def test_feedback_resists_abuse(tamis: Tamis) -> None:
    for path, body in (("votes", {"useful": True, "passage": PRICE}), ("open-questions", ASK)):
        assert tamis.http.post(f"/v1/{path}", json=body).status_code == 404  # hors du relais
    for bad in ({"question": " "}, {"question": "x" * 301}, {"reason": "autre"}, {"ip": "1"}):
        assert post(tamis, "open-questions", {**ASK, **bad}, "3.3.3.3") == 422, bad
    codes = [post(tamis, "open-questions", ASK, "2.2.2.2") for _ in range(6)]
    assert codes == [202] * 5 + [429]
    tamis.sql(
        "INSERT INTO open_questions (question, reason)"
        " SELECT 'question ' || n, 'unknown' FROM generate_series(1, 299) n"
    )
    assert post(tamis, "open-questions", {**ASK, "question": "Une de trop"}) == 202
    assert tamis.sql("SELECT count(*) FROM open_questions") == [(300,)]
