"""L'assistant du site : réservé au relais, limité, et muet plutôt que faux."""

import json
from collections.abc import Callable
from typing import Any

import pytest
from helpers import RELAY, Tamis
from tamis_api.assistant import Assistant, Reply, Unavailable, open_helper
from tamis_api.explain import Question
from tamis_api.helpdesk import RULES

ASKED = {"question": "Est-ce gratuit ?"}
GOOD = {"connu": True, "reponse": "Oui, Tamis est **gratuit**.", "page": "/conditions"}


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
    assert answer.json() == {
        "status": "answered", "answer": "Oui, Tamis est gratuit.", "page": "/conditions",
    }  # fmt: skip
    [question] = fake.questions
    assert question.system == RULES
    assert json.loads(question.content) == {
        "echanges": [{"question": "Bonjour", "reponse": "Bonjour."}],
        "question": "Est-ce gratuit ?",
    }


@pytest.mark.parametrize(
    ("reply", "status"),
    [
        ({**GOOD, "connu": False}, "unknown"),
        ({**GOOD, "reponse": ""}, "unknown"),
        ({**GOOD, "reponse": "Voyez https://exemple.org"}, "unknown"),
        ({**GOOD, "reponse": "x" * 901}, "unknown"),
        ("texte", "unavailable"),
        (Unavailable("http_500"), "unavailable"),
    ],
)
def test_no_doubtful_answer(ask: Callable[..., Any], reply: Any, status: str) -> None:
    assert ask(reply)[0].json() == {"status": status, "answer": None, "page": None}


def test_an_unknown_page_is_dropped(ask: Callable[..., Any]) -> None:
    assert ask({**GOOD, "page": "https://exemple.org"})[0].json()["page"] is None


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
    assert tamis.http.post("/v1/questions", json=ASKED, headers=RELAY).json()["status"] == (
        "unavailable"
    )
