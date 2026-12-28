"""L'assistant du site : réservé au relais, limité, et muet plutôt que faux."""

import json
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from helpers import RELAY, Tamis
from tamis_api.assistant import Helper, Reply, Unavailable, open_helper
from tamis_api.explain import Question
from tamis_api.helpdesk import GIVEN, RULES

ASKED = {"question": "Est-ce gratuit ?"}
GOOD = "SOURCES : 1\nOui, Tamis est **gratuit**."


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

    def stream(self, question: Question) -> Iterator[str | int]:
        """Un caractère à la fois : le découpage le plus gênant possible."""
        self.questions.append(question)
        for part in self.reply if isinstance(self.reply, list) else [self.reply]:
            if isinstance(part, Exception):
                raise part
            yield from part
        yield 10


def steps(answer: Any) -> list[dict[str, Any]]:
    assert answer.headers["content-type"].startswith("text/event-stream"), answer.text
    return [json.loads(part.removeprefix("data: ")) for part in answer.text.split("\n\n")[:-1]]


def done(answer: Any) -> dict[str, Any]:
    *_, last = steps(answer)
    assert last.pop("type") == "done"
    return last


@pytest.fixture
def ask(tamis: Tamis) -> Callable[..., Any]:
    def send(reply: Any, body: dict[str, Any] = ASKED, **headers: str) -> Any:
        services, fake = tamis.app.state.services, Fake(reply)
        services.helper = Helper(fake, services.settings, services.database)  # type: ignore[arg-type]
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
    found, kept, *texts, last = steps(answer)
    assert found == {"type": "found", "titles": [p["titre"] for p in sent["passages"]]}
    [source] = last["sources"]
    assert kept == {"type": "kept", "numbers": [1], "sources": [source]}
    # Mot par mot, et jamais un mot à moitié ni une marque de mise en forme.
    assert [t["text"] for t in texts] == ["Oui,", " Tamis", " est", " gratuit."]
    assert (source["title"], source["text"]) == (first["titre"], first["texte"])
    assert source["url"] == "/conditions"
    assert {k: v for k, v in last.items() if k not in ("type", "sources", "next")} == {
        "status": "answered", "answer": "Oui, Tamis est gratuit.", "page": "/conditions",
    }  # fmt: skip


@pytest.mark.parametrize(
    ("reply", "status"),
    [
        ("SOURCES : aucune", "unknown"),
        ("SOURCES : aucune\nMais voici mon avis.", "unknown"),
        ("SOURCES : 1", "unknown"),
        ("SOURCES : 1\nVoyez https://exemple.org", "unknown"),
        ("SOURCES : 1\n" + "x " * 451, "unknown"),
        ("SOURCES : 0, 99, 100", "unknown"),
        ("Oui, c'est gratuit.\nSOURCES : 1", "unknown"),
        ("", "unknown"),
        (Unavailable("http_500"), "passages"),
        ([GOOD, Unavailable("network")], "passages"),
    ],
)
def test_no_doubtful_answer(ask: Callable[..., Any], reply: Any, status: str) -> None:
    """Sans IA, les passages trouvés. Une réponse douteuse n'est jamais montrée."""
    answer = ask(reply)[0]
    body = done(answer)
    assert "://" not in "".join(s.get("text", "") for s in steps(answer))
    assert (body["status"], body["answer"], body["page"]) == (status, None, None)
    assert len(body["sources"]) == (3 if status == "passages" else 0)


def test_a_source_is_cited_once(ask: Callable[..., Any]) -> None:
    sources = done(ask("**Sources : 2, 1, 2, 40**\nOui, c'est gratuit.")[0])["sources"]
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
    answer = done(tamis.http.post("/v1/questions", json=body, headers=RELAY))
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
    codes = [ask(GOOD, ASKED, **RELAY, **{"X-Visitor-IP": "1.1.1.1"})[0] for _ in range(31)]
    assert [c.status_code for c in codes] == [200] * 30 + [429]
    assert 0 < int(codes[-1].headers["retry-after"]) <= 3600
    assert ask(GOOD, ASKED, **RELAY, **{"X-Visitor-IP": "2.2.2.2"})[0].status_code == 200


def test_without_a_key(tamis: Tamis) -> None:
    services = tamis.app.state.services
    assert open_helper(services.settings, services.database) is None
    answer = done(tamis.http.post("/v1/questions", json=ASKED, headers=RELAY))
    assert answer["status"] == "passages"
    assert answer["sources"][0]["title"] == "Prix"


def test_an_answer_leads_to_others(ask: Callable[..., Any]) -> None:
    """Des questions dont la réponse existe : ni celle qu'on vient de lire, ni une déjà posée."""
    first = done(ask(GOOD)[0])["next"]
    assert len(first) == 2
    assert "Est-ce gratuit ?" not in first
    before = {"question": first[0], "answer": "Oui."}
    assert first[0] not in done(ask(GOOD, {**ASKED, "previous": [before]})[0])["next"]
    assert done(ask("SOURCES : aucune")[0])["next"] == []
