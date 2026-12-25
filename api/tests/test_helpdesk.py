"""L'assistant du site : réservé au relais, limité, et muet plutôt que faux."""

import json
from collections.abc import Callable
from typing import Any

import pytest
from helpers import RELAY, Tamis
from tamis_api.assistant import Assistant, Reply, Unavailable, open_helper
from tamis_api.explain import Question
from tamis_api.helpdesk import GIVEN, RULES

ASKED = {"question": "Est-ce gratuit ?"}
GOOD = {"connu": True, "reponse": "Oui, Tamis est **gratuit**.", "sources": [1]}


class Fake:
    name, attempts = "faux", 1

    def __init__(self, reply: Any) -> None:
        self.reply = reply
        self.questions: list[Question] = []

    def ask(self, question: Question) -> Reply:
        self.questions.append(question)
        if isinstance(self.reply, Exception):
            raise self.reply
        return Reply(self.reply, 10)


@pytest.fixture
def ask(tamis: Tamis) -> Callable[..., Any]:
    def send(reply: Any, body: dict[str, Any] = ASKED, **headers: str) -> Any:
        services, fake = tamis.app.state.services, Fake(reply)
        services.helper = Assistant(fake, services.settings, services.database)  # type: ignore[arg-type]
        answer = tamis.http.post("/v1/questions", json=body, headers=headers or RELAY)
        return answer, fake

    return send


def test_an_answer(ask: Callable[..., Any]) -> None:
    before = {"question": "Bonjour", "answer": "Bonjour."}
    answer, fake = ask(GOOD, {**ASKED, "previous": [before]})
    [question] = fake.questions
    assert question.system == RULES
    sent = json.loads(question.content)
    assert sent["echanges"] == [{"question": "Bonjour", "reponse": "Bonjour."}]
    assert sent["question"] == "Est-ce gratuit ?"
    assert [p["numero"] for p in sent["passages"]] == list(range(1, GIVEN + 1))
    first = sent["passages"][0]
    assert first["titre"] == "Prix"
    [source] = answer.json().pop("sources")
    assert (source["title"], source["text"]) == (first["titre"], first["texte"])
    assert source["url"].startswith("https://github.com/Romeo-Kouame/tamis/blob/main/")
    assert {k: v for k, v in answer.json().items() if k != "sources"} == {
        "status": "answered", "answer": "Oui, Tamis est gratuit.", "page": "/conditions",
    }  # fmt: skip


@pytest.mark.parametrize(
    ("reply", "status"),
    [
        ({**GOOD, "connu": False}, "unknown"),
        ({**GOOD, "reponse": ""}, "unknown"),
        ({**GOOD, "reponse": "Voyez https://exemple.org"}, "unknown"),
        ({**GOOD, "reponse": "x" * 901}, "unknown"),
        ({**GOOD, "sources": []}, "unknown"),
        ({**GOOD, "sources": [0, 99, -1, "1"]}, "unknown"),
        ("texte", "passages"),
        (Unavailable("http_500"), "passages"),
    ],
)
def test_no_doubtful_answer(ask: Callable[..., Any], reply: Any, status: str) -> None:
    """Sans IA, les passages trouvés. Une réponse douteuse n'est jamais montrée."""
    body = ask(reply)[0].json()
    assert (body["status"], body["answer"], body["page"]) == (status, None, None)
    assert len(body["sources"]) == (3 if status == "passages" else 0)


def test_a_source_is_cited_once(ask: Callable[..., Any]) -> None:
    sources = ask({**GOOD, "sources": [2, 1, 2, 40]})[0].json()["sources"]
    assert len(sources) == 2
    assert sources[1]["title"] == "Prix"


def test_a_follow_up_is_understood(ask: Callable[..., Any]) -> None:
    before = {"question": "Quelle taille de fichier est acceptée ?", "answer": "10 Mo."}
    _, fake = ask(GOOD, {"question": "Et pour Excel ?", "previous": [before]})
    titles = [p["titre"] for p in json.loads(fake.questions[0].content)["passages"]]
    assert "Formats et taille des fichiers acceptés" in titles
    assert len(titles) == GIVEN


def test_a_change_of_subject_is_understood(tamis: Tamis) -> None:
    """La question précédente ne passe pas devant la nouvelle, surtout sans IA."""
    before = {"question": "Est-ce gratuit ?", "answer": "Oui."}
    body = {"question": "Puis-je envoyer un PDF ?", "previous": [before]}
    answer = tamis.http.post("/v1/questions", json=body, headers=RELAY).json()
    assert "Formats et taille des fichiers acceptés" in [s["title"] for s in answer["sources"]]


def test_a_question_without_useful_words(ask: Callable[..., Any]) -> None:
    _, fake = ask(GOOD, {"question": "C'est quoi ce truc ?"})
    titles = [p["titre"] for p in json.loads(fake.questions[0].content)["passages"]]
    assert "À quoi sert Tamis" in titles


@pytest.mark.parametrize(
    "body",
    [
        {}, {"question": " "}, {"question": "x" * 301}, {**ASKED, "autre": 1},
        {**ASKED, "previous": [{"question": "a", "answer": "b"}] * 4},
    ],
)  # fmt: skip
def test_bad_questions(ask: Callable[..., Any], body: dict[str, Any]) -> None:
    answer, fake = ask(GOOD, body)
    assert answer.status_code == 422
    assert not fake.questions


def test_only_the_site_can_ask(ask: Callable[..., Any]) -> None:
    answer, fake = ask(GOOD, ASKED, **{"X-Relay-Secret": "faux"})
    assert answer.status_code == 404
    assert not fake.questions


def test_a_visitor_is_limited_alone(ask: Callable[..., Any]) -> None:
    codes = [ask(GOOD, ASKED, **RELAY, **{"X-Visitor-IP": "1.1.1.1"})[0] for _ in range(13)]
    assert [c.status_code for c in codes] == [200] * 12 + [429]
    assert 0 < int(codes[-1].headers["retry-after"]) <= 3600
    assert ask(GOOD, ASKED, **RELAY, **{"X-Visitor-IP": "2.2.2.2"})[0].status_code == 200


def test_without_a_key(tamis: Tamis) -> None:
    services = tamis.app.state.services
    assert open_helper(services.settings, services.database) is None
    answer = tamis.http.post("/v1/questions", json=ASKED, headers=RELAY).json()
    assert answer["status"] == "passages"
    assert answer["sources"][0]["title"] == "Prix"
