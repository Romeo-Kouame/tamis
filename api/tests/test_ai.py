"""IA : rien de confidentiel ne part, aucun chiffre ne change, aucune panne ne bloque."""

import json
import logging
import re
import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import pytest
from helpers import Tamis
from tamis_api import assistant as ai
from tamis_api.assistant import PUBLIC_SHARE, Assistant, Groq, Reply, Unavailable, open_assistant
from tamis_api.explain import RULES, Question, _checked, _Fact

QUESTION = Question("consigne", "{}", {"type": "object"})


class Fake:
    """Un fournisseur dont le test écrit la réponse."""

    name, attempts = "faux", 2

    def __init__(self, write: Callable[[dict[str, Any]], Any]) -> None:
        self.write = write
        self.questions: list[Question] = []

    def ask(self, question: Question) -> Reply:
        self.questions.append(question)
        return Reply(self.write(json.loads(question.content)), 1000)


def good(asked: dict[str, Any]) -> dict[str, Any]:
    """Des textes corrects : ils citent le premier repère de chaque constat."""

    def cite(finding: dict[str, Any]) -> str:
        return next(iter(finding["reperes"]), "")

    findings = [f for f in asked["constats"] if f["reperes"]]
    return {
        "decisions": [
            {
                "id": f["id"], "lien": "fort",
                "explication": f"Regardez {cite(f)} : c'est là que tout se joue.",
                "action": f"Comparez {cite(f)} avec les autres avant d'agir.",
            }
            for f in findings
        ],
        "reponse": f"Commencez par {cite(findings[0])}, le cas le plus net.",
    }  # fmt: skip


def analyse(
    tamis: Tamis, content: bytes, provider: Any = None, **fields: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Le résultat et le tableau de bord d'une analyse complète."""
    if provider:
        services = tamis.app.state.services
        tamis.dispatcher._assistant = Assistant(provider, services.settings, services.database)
    awa = tamis.key()
    job = tamis.send(awa, content, mode="auto", **fields).json()["id"]
    tamis.work()
    status = tamis.http.get(f"/v1/jobs/{job}", headers=awa).json()
    assert status["status"] == "completed", status
    parts = [tamis.http.get(f"/v1/jobs/{job}/{p}", headers=awa) for p in ("result", "dashboard")]
    return parts[0].json(), parts[1].json()


def test_no_data_leaves(tamis: Tamis, sales: bytes) -> None:
    provider = Fake(good)
    result, _ = analyse(tamis, sales, provider, objective="Vendre plus")
    [question] = provider.questions
    asked = json.loads(question.content)
    assert question.system == RULES
    assert asked["objectif"] == "Vendre plus"
    assert {c["nom"] for c in asked["colonnes"]} == {"Date", "Ville", "Montant"}

    sent = question.content.lower()
    lines = sales.decode().splitlines()
    cells = {cell.lower() for line in lines[1:] for cell in line.split(";") if len(cell) > 1}
    assert not [cell for cell in cells if cell in sent]
    assert "téléphone" not in sent  # colonne sensible, nom compris
    # Aucun chiffre du tout, sauf ceux des repères et des identifiants de constat.
    assert not re.search(r"\d", re.sub(r"\{\{r\d+\}\}|\"c\d+\"", "", question.content))
    # Les vraies valeurs n'apparaissent que dans le résultat.
    assert result["texts"] == "ai"
    assert "Korhogo" in result["answer"]
    assert "{{" not in json.dumps(result)


def test_same_figures_with_and_without_ai(tamis: Tamis, sales: bytes) -> None:
    plain, cube = analyse(tamis, sales, objective="Vendre plus")
    written, same_cube = analyse(tamis, sales, Fake(good), objective="Vendre plus")
    assert plain["texts"] == "standard"
    assert written["texts"] == "ai"
    assert cube == same_cube

    def facts(result: dict[str, Any]) -> dict[str, Any]:
        kept = {k: v for k, v in result.items() if k not in ("texts", "answer", "decisions")}
        texts = ("explanation", "action")
        decisions = [{k: v for k, v in d.items() if k not in texts} for d in result["decisions"]]
        return {**kept, "decisions": sorted(decisions, key=lambda d: d["id"])}

    assert facts(plain) == facts(written)


def test_ai_can_be_refused(tamis: Tamis, sales: bytes) -> None:
    provider = Fake(good)
    result, _ = analyse(tamis, sales, provider, ai="false")
    assert provider.questions == []
    assert result["texts"] == "standard"


def outage(_: Any) -> Any:
    raise Unavailable("http_500", 0)


def surprise(_: Any) -> Any:
    raise RuntimeError("panne imprévue")


@pytest.mark.parametrize(
    "write",
    [
        outage, surprise, lambda _: None, lambda _: "texte", lambda _: [], lambda _: {},
        lambda _: {"decisions": [{"id": 3}, "x", {"id": "c99"}], "reponse": 5},
        lambda _: {"decisions": {"id": "c1"}, "reponse": None},
    ],
)  # fmt: skip
def test_a_failing_ai_blocks_nothing(tamis: Tamis, sales: bytes, write: Any) -> None:
    result, _ = analyse(tamis, sales, Fake(write))
    assert result["texts"] == "standard"
    assert result["decisions"][0]["action"]


@pytest.mark.parametrize(
    ("text", "kept"),
    [
        ("{{R}} se vend mieux que les autres villes.", True),
        ("« {{R}} » se vend mieux que les autres villes.", True),
        ("« Montant » est plus élevé pour {{R}}, à regarder en premier.", True),
        ("{{R}} vend 30 % de plus que les autres villes.", False),
        ("{{R}} vend deux fois plus que les autres villes.", False),
        ("{{R}} vend le double des autres villes.", False),
        ("{{R}} vend ½ fois plus que les autres villes.", False),
        ("{{r99}} se vend mieux que les autres villes.", False),
        ("{{R}} est en dessous des autres villes.", False),
        ("Une certaine ville se vend mieux que les autres.", False),
        ("Voyez {{R}} sur https://exemple.org pour en savoir plus.", False),
        ("<b>{{R}}</b> se vend mieux que les autres villes.", False),
        ("{{R}} " + "très " * 100, False),
        ("{{R}} passe devant : revoyez vos prix, comparez\u2011les aux autres.", True),
    ],
)
def test_texts_are_checked(tamis: Tamis, sales: bytes, text: str, kept: bool) -> None:
    def write(asked: dict[str, Any]) -> dict[str, Any]:
        [finding] = [f for f in asked["constats"] if "au-dessus des autres" in f["constat"]][:1]
        first = next(iter(finding["reperes"]))
        entry = {
            "id": finding["id"], "lien": "aucun",
            "explication": text.replace("{{R}}", first), "action": "Vérifiez ce cas en premier.",
        }  # fmt: skip
        return {"decisions": [entry], "reponse": ""}

    result, _ = analyse(tamis, sales, Fake(write))
    explained = [d["explanation"] for d in result["decisions"] if d["explanation"]]
    assert bool(explained) is kept
    assert not explained or ("Korhogo" in explained[0] and "« «" not in explained[0])
    assert not explained or "\u2011" not in explained[0]  # absent de la police du rapport


def test_a_share_says_what_it_counts() -> None:
    share = _Fact(None, ("Livraison", "Ville"), {"r1": "« En retard »", "r2": "« Korhogo »"},  # type: ignore[arg-type]
                  True, False, ("Livraison", "r1"), {})  # fmt: skip
    vague = "À {{r2}}, la part de « Livraison » est plus élevée qu'ailleurs."
    exact = "À {{r2}}, la part de {{r1}} dans « Livraison » est plus élevée qu'ailleurs."
    assert _checked(vague, [share]) is None
    assert _checked(exact, [share]) == (
        "À « Korhogo », la part de « En retard » dans « Livraison » est plus élevée qu'ailleurs."
    )


def test_daily_limit_and_retry(start: Callable[..., Tamis]) -> None:
    tamis = start(ai_daily_calls=3)
    services = tamis.app.state.services
    provider = Fake(outage)
    helper = Assistant(provider, services.settings, services.database)  # type: ignore[arg-type]
    assert helper.ask(QUESTION, "a") is None
    assert len(provider.questions) == 2  # un seul nouvel essai
    provider.write = lambda _: {"ok": True}
    assert helper.ask(QUESTION, "b") == {"ok": True}
    assert helper.ask(QUESTION, "c") is None  # plafond atteint : aucun appel
    assert len(provider.questions) == 3
    assert tamis.sql("SELECT provider, calls, tokens FROM llm_usage_daily") == [("faux", 3, 1000)]
    huge = Question("x" * 40_000, "{}", {})
    tamis.sql("DELETE FROM llm_usage_daily")
    assert helper.ask(huge, "d") is None
    assert len(provider.questions) == 3


def test_visitors_leave_a_share_to_clients(start: Callable[..., Tamis]) -> None:
    services = start(ai_daily_calls=4).app.state.services
    provider = Fake(lambda _: {"ok": True})
    helper = Assistant(provider, services.settings, services.database)  # type: ignore[arg-type]
    asked = [helper.ask(QUESTION, "assistant", PUBLIC_SHARE) for _ in range(4)]
    assert asked == [{"ok": True}] * 3 + [None]
    assert helper.ask(QUESTION, "question") == {"ok": True}


def test_no_key_means_no_ai(tamis: Tamis) -> None:
    services = tamis.app.state.services
    for provider, expected in (("", None), ("groq", None), ("ollama", "ollama")):
        changed = type(services.settings)(
            **{**vars(services.settings), "ai_provider": provider, "groq_key": ""}
        )
        opened = open_assistant(changed, services.database)
        assert (opened and opened._provider.name) == expected


@pytest.fixture
def groq(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, Any]]:
    """Un faux serveur Groq sur ce PC."""
    seen: dict[str, Any] = {"status": 200, "body": b"", "headers": {}}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            seen["sent"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen["authorization"] = self.headers["Authorization"]
            self.send_response(seen["status"])
            for name, value in seen["headers"].items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(seen["body"])

        def log_message(self, *_: Any) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(ai, "GROQ_URL", f"http://127.0.0.1:{server.server_port}/")
    yield seen
    server.shutdown()
    server.server_close()


def test_groq_answers(groq: dict[str, Any]) -> None:
    message = {"message": {"content": '{"reponse": "é"}'}}
    groq["body"] = json.dumps({"choices": [message], "usage": {"total_tokens": 12}}).encode()
    assert Groq("modele", "cle-secrete").ask(QUESTION) == Reply({"reponse": "é"}, 12)
    assert groq["authorization"] == "Bearer cle-secrete"
    assert groq["sent"]["response_format"]["json_schema"]["strict"] is True


def test_groq_streams(groq: dict[str, Any]) -> None:
    def part(text: str) -> bytes:
        return b"data: " + json.dumps({"choices": [{"delta": {"content": text}}]}).encode()

    end = b'data: {"choices": [], "usage": {"total_tokens": 12}}'
    first = b'data: {"choices": [{"delta": {"role": "assistant"}}]}'
    groq["body"] = b"\n\n".join([first, part("é"), part("té"), end, b"data: [DONE]", b""])
    assert list(Groq("modele", "cle-secrete").stream(QUESTION)) == ["é", "té", 12]
    assert groq["sent"]["stream"] is True
    assert groq["sent"]["include_reasoning"] is False  # la réflexion de l'IA ne sort jamais
    assert "response_format" not in groq["sent"]
    groq["body"] = part("é") + b"\n\ndata: {abc\n\n"
    with pytest.raises(Unavailable, match="bad_reply"):
        list(Groq("modele", "cle-secrete").stream(QUESTION))


@pytest.mark.parametrize(
    ("status", "headers", "body", "reason", "wait"),
    [
        (500, {}, b"", "http_500", 1),
        (401, {}, b"cle-secrete", "http_401", None),
        (429, {"Retry-After": "3"}, b"", "http_429", 3),
        (429, {"Retry-After": "900"}, b"", "http_429", None),
        (429, {}, b"", "http_429", None),
        (200, {}, b"<html>", "bad_reply", 1),
        (200, {}, b'{"choices": []}', "bad_reply", 0),
    ],
)
def test_groq_failures(
    groq: dict[str, Any], status: int, headers: Any, body: bytes, reason: str, wait: float | None
) -> None:
    groq.update(status=status, headers=headers, body=body)
    with pytest.raises(Unavailable) as problem:
        Groq("modele", "cle-secrete").ask(QUESTION)
    assert (problem.value.reason, problem.value.wait) == (reason, wait)


def test_logs_keep_no_text(tamis: Tamis, sales: bytes, caplog: pytest.LogCaptureFixture) -> None:
    logger = logging.getLogger("tamis")
    logger.addHandler(caplog.handler)
    try:
        analyse(tamis, sales, Fake(good), objective="Objectif très secret")
    finally:
        logger.removeHandler(caplog.handler)
    shown = " ".join(str(vars(record)) for record in caplog.records)
    assert "'outcome': 'ok'" in shown
    assert "secret" not in shown
    assert "Korhogo" not in shown
