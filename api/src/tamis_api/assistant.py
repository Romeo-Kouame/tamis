"""Accès à l'IA : Groq en ligne, Ollama en local. Une panne n'arrête jamais une analyse."""

import http.client
import json
import logging
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from tamis_api.config import Settings
from tamis_api.database import Database
from tamis_api.explain import Question
from tamis_api.logs import write

log = logging.getLogger("tamis")

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MAX_QUESTION = 30_000  # caractères
MAX_REPLY = 200_000  # octets
MAX_TOKENS = 4000
PUBLIC_SHARE = 0.75  # part du budget du jour ouverte aux visiteurs ; le reste sert aux clients
LONGEST_WAIT = 10  # secondes acceptées avant un nouvel essai


@dataclass(frozen=True)
class Reply:
    content: Any
    tokens: int


class Unavailable(Exception):
    def __init__(self, reason: str, wait: float | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.wait = wait  # None : inutile de réessayer


class Groq:
    attempts = 2

    def __init__(self, model: str, key: str, name: str = "groq", seconds: int = 20) -> None:
        self._model, self._key, self.name, self.seconds = model, key, name, seconds

    def ask(self, question: Question) -> Reply:
        answer = _post(
            GROQ_URL,
            {
                "model": self._model,
                "messages": _messages(question),
                "temperature": 0.2,
                "reasoning_effort": "medium",
                "max_completion_tokens": MAX_TOKENS,
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "explications", "strict": True, "schema": question.schema
                    },
                },
            },
            self.seconds,
            {"Authorization": f"Bearer {self._key}"},
        )  # fmt: skip
        return _read(
            lambda: (answer["choices"][0]["message"]["content"], answer["usage"]["total_tokens"])
        )

    def stream(self, question: Question) -> Iterator[str | int]:
        """Le texte par morceaux, puis le nombre de jetons. Groq refuse ici tout format imposé."""
        body = {
            "model": self._model,
            "messages": _messages(question),
            "temperature": 0.2,
            "reasoning_effort": "medium",
            "include_reasoning": False,
            "max_completion_tokens": MAX_TOKENS,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        size = 0
        with _open(
            GROQ_URL, body, self.seconds, {"Authorization": f"Bearer {self._key}"}
        ) as answer:
            for line in answer:
                size += len(line)
                if size > MAX_REPLY:
                    raise Unavailable("bad_reply")
                data = line.removeprefix(b"data: ").strip()
                if data == line.strip() or data == b"[DONE]":
                    continue
                part = json.loads(data)
                for choice in part.get("choices", []):
                    if text := choice["delta"].get("content"):
                        yield str(text)
                if usage := part.get("usage"):
                    yield int(usage["total_tokens"])


class Ollama:
    name, attempts, seconds = "ollama", 1, 150  # un petit modèle sans carte graphique est lent

    def __init__(self, model: str, url: str) -> None:
        self._model, self._url = model, url.rstrip("/")

    def ask(self, question: Question) -> Reply:
        answer = _post(
            f"{self._url}/api/chat",
            {
                "model": self._model,
                "messages": _messages(question),
                "stream": False,
                "format": question.schema,
                "keep_alive": "1m",
                "options": {"temperature": 0.2, "num_ctx": 8192, "num_predict": MAX_TOKENS},
            },
            self.seconds,
            {},
        )
        return _read(
            lambda: (
                answer["message"]["content"],
                answer.get("prompt_eval_count", 0) + answer.get("eval_count", 0),
            )
        )


class Assistant:
    """Le fournisseur choisi, avec ses nouveaux essais et son plafond quotidien."""

    def __init__(self, provider: Groq | Ollama, settings: Settings, database: Database) -> None:
        self._provider = provider
        self._database = database
        self._calls, self._tokens = settings.ai_daily_calls, settings.ai_daily_tokens

    def ask(self, question: Question, job: str, share: float = 1) -> Any | None:
        """La réponse décodée, ou None. Le journal ne garde que le motif, jamais les textes."""
        started, reason, tokens = time.monotonic(), "ok", 0
        content = None
        for attempt in range(self._provider.attempts):
            if refused := self._refused(question, share):
                reason = refused
                break
            try:
                reply = self._provider.ask(question)
            except Unavailable as problem:
                reason = problem.reason
                if problem.wait is None or attempt + 1 == self._provider.attempts:
                    break
                time.sleep(problem.wait)
                continue
            content, tokens, reason = reply.content, reply.tokens, "ok"
            self._count(tokens)
            break
        self._log(job, reason, tokens, started)
        return content

    def _refused(self, question: Question, share: float) -> str | None:
        if len(question.system) + len(question.content) > MAX_QUESTION:
            return "question_too_long"
        return None if self._reserve(share) else "daily_limit"

    def _log(self, job: str, reason: str, tokens: int, started: float) -> None:
        write(
            log, "ia", job_id=job, provider=self._provider.name, outcome=reason, tokens=tokens,
            ms=round((time.monotonic() - started) * 1000),
        )  # fmt: skip

    def _reserve(self, share: float) -> bool:
        """Compte l'appel avant de le faire : des appels simultanés ne dépassent pas le plafond."""
        with self._database.system() as db:
            return bool(
                db.execute(
                    "INSERT INTO llm_usage_daily AS u (provider, calls) VALUES (%s, 1)"
                    " ON CONFLICT (day, provider) DO UPDATE SET calls = u.calls + 1"
                    " WHERE u.calls < %s AND u.tokens < %s RETURNING calls",
                    [self._provider.name, int(self._calls * share), int(self._tokens * share)],
                ).fetchone()
            )

    def _count(self, tokens: int) -> None:
        with self._database.system() as db:
            db.execute(
                "UPDATE llm_usage_daily SET tokens = tokens + %s"
                " WHERE provider = %s AND day = (SELECT max(day) FROM llm_usage_daily"
                " WHERE provider = %s)",
                [tokens, self._provider.name, self._provider.name],
            )


class Helper(Assistant):
    """L'assistant du site : le même plafond, mais une réponse qui arrive par morceaux."""

    _provider: Groq

    def stream(self, question: Question, job: str, share: float = 1) -> Iterator[str]:
        """Le texte au fur et à mesure. Lève Unavailable, même après un début de réponse."""
        started, reason, tokens = time.monotonic(), "abandoned", 0
        try:
            for attempt in range(self._provider.attempts):
                if refused := self._refused(question, share):
                    raise Unavailable(refused)
                begun = False
                try:
                    for part in self._provider.stream(question):
                        if isinstance(part, int):
                            tokens = part
                        else:
                            begun = True
                            yield part
                    reason = "ok"
                    return
                except Unavailable as problem:
                    # Un texte déjà montré ne se recommence pas.
                    if begun or problem.wait is None or attempt + 1 == self._provider.attempts:
                        raise
                    time.sleep(problem.wait)
        except Unavailable as problem:
            reason = problem.reason
            raise
        finally:
            if tokens:
                self._count(tokens)
            self._log(job, reason, tokens, started)


def open_assistant(settings: Settings, database: Database) -> Assistant | None:
    provider: Groq | Ollama
    match settings.ai_provider:
        case "groq" if settings.groq_key:
            provider = Groq(settings.ai_model or "openai/gpt-oss-120b", settings.groq_key)
        case "ollama":
            provider = Ollama(settings.ai_model or "qwen2.5:3b", settings.ollama_url)
        case _:
            return None
    return Assistant(provider, settings, database)


def open_helper(settings: Settings, database: Database) -> Helper | None:
    """L'assistant du site. Groq compte chaque modèle à part : il ne prive pas les analyses."""
    if settings.ai_provider == "groq" and settings.groq_key:
        groq = Groq("openai/gpt-oss-20b", settings.groq_key, "groq-assistant", seconds=8)
        return Helper(groq, settings, database)
    return None


def _messages(question: Question) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": question.system},
        {"role": "user", "content": question.content},
    ]


def _post(url: str, body: dict[str, Any], seconds: float, headers: dict[str, str]) -> Any:
    with _open(url, body, seconds, headers) as answer:
        return json.loads(answer.read(MAX_REPLY))


@contextmanager
def _open(url: str, body: dict[str, Any], seconds: float, headers: dict[str, str]) -> Iterator[Any]:
    """La réponse ouverte. Toute panne, à l'ouverture ou à la lecture, devient Unavailable."""
    request = urllib.request.Request(  # noqa: S310 (adresse fixe ou réglée par le propriétaire)
        url,
        json.dumps(body).encode(),
        {"Content-Type": "application/json", "User-Agent": "python-client/1.0", **headers},
    )
    try:
        with urllib.request.urlopen(request, timeout=seconds) as answer:  # noqa: S310
            yield answer
    except urllib.error.HTTPError as error:
        code = error.code
        wait: float | None = 1 if code >= 500 or code == 400 else None  # 400 : JSON mal formé
        if code == 429:
            try:
                wait = float(error.headers.get("Retry-After", ""))
            except ValueError:
                wait = None
            wait = wait if wait is not None and wait <= LONGEST_WAIT else None
        raise Unavailable(f"http_{code}", wait) from None
    except TimeoutError:
        raise Unavailable("timeout", 0) from None
    except OSError as error:
        late = isinstance(getattr(error, "reason", None), TimeoutError)
        raise Unavailable("timeout" if late else "network", 1) from None
    except KeyError, IndexError, TypeError, ValueError, http.client.HTTPException:
        raise Unavailable("bad_reply", 1) from None


def _read(extract: Any) -> Reply:
    try:
        text, tokens = extract()
        return Reply(json.loads(text), int(tokens))
    except KeyError, IndexError, TypeError, ValueError:
        raise Unavailable("bad_reply", 0) from None
