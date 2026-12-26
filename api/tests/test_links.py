"""Lire une feuille Google Sheets publique, sans jamais suivre une adresse étrangère."""

import http.client
import io
from collections.abc import Iterator
from typing import Any

import pytest
from helpers import Tamis
from tamis_api import links

DOC = "1AbCdEfGhIjKlMnOpQrStUvWxYz_0123456789-abcd"
HOME = "https://docs.google.com/spreadsheets"
LINK = f"{HOME}/d/{DOC}/edit?usp=sharing#gid=42"
CSV = b"ville,prix\nMan,3\n"


class Answer:
    def __init__(self, status: int = 200, body: bytes = CSV, **headers: str) -> None:
        self.status, self._body = status, io.BytesIO(body)
        self._headers = {"Content-Type": "text/csv; charset=utf-8"} | {
            k.replace("_", "-"): v for k, v in headers.items()
        }

    def read(self, size: int) -> bytes:
        return self._body.read(size)

    def getheader(self, name: str, default: str = "") -> str:
        return self._headers.get(name, default)


@pytest.fixture
def google(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """Un faux Google : les réponses à donner, et les adresses demandées."""
    answers: list[Answer] = []
    asked: list[str] = []

    class Connection:
        def __init__(self, host: str, timeout: int) -> None:
            self.host = host

        def request(self, method: str, path: str, headers: dict[str, str]) -> None:
            asked.append(self.host + path)

        def getresponse(self) -> Answer:
            return answers.pop(0)

        def close(self) -> None: ...

    monkeypatch.setattr(http.client, "HTTPSConnection", Connection)
    yield answers, asked


@pytest.mark.parametrize(
    ("url", "path"),
    [
        (LINK, f"d/{DOC}/export?format=csv&gid=42"),
        (f"{HOME}/u/0/d/{DOC}", f"d/{DOC}/export?format=csv"),
        (f"{HOME}/d/e/{DOC}/pubhtml?gid=7", f"d/e/{DOC}/pub?output=csv&single=true&gid=7"),
        (f"http://docs.google.com/spreadsheets/d/{DOC}", None),
        (f"https://docs.google.com.exemple.org/spreadsheets/d/{DOC}", None),
        (f"https://exemple.org/?x={HOME}/d/{DOC}", None),
        (f"https://docs.google.com/document/d/{DOC}", None),
        (f"{HOME}/d/court", None),
    ],
)
def test_only_the_document_is_kept(url: str, path: str | None) -> None:
    assert links.export_path(url) == (path and f"/spreadsheets/{path}")


def test_a_public_sheet(tamis: Tamis, google: Any) -> None:
    answers, asked = google
    answers += [
        Answer(307, b"", Location="https://doc-0s-sheets.googleusercontent.com/export/abc?x=1"),
        Answer(Content_Disposition="attachment; filename=\"Ventes-mars.csv\"; filename*=UTF-8''V"),
    ]
    answer = tamis.http.post("/v1/sheets", json={"url": LINK}, headers=tamis.key())
    assert (answer.status_code, answer.content) == (200, CSV)
    assert answer.headers["content-disposition"].endswith('.csv"')
    assert asked[1] == "doc-0s-sheets.googleusercontent.com/export/abc?x=1"


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (Answer(302, Location="https://accounts.google.com/ServiceLogin"), (422, "sheet_private")),
        (Answer(302, Location="https://exemple.org/"), (422, "sheet_private")),
        (Answer(302, Location="http://docs.google.com/"), (422, "sheet_private")),
        (Answer(Content_Type="text/html"), (422, "sheet_private")),
        (Answer(404), (404, "sheet_not_found")),
        (Answer(500), (502, "sheet_unavailable")),
        (Answer(body=b"a" * (10 * 1024 * 1024 + 1)), (413, "too_large")),
    ],
)
def test_refusals(tamis: Tamis, google: Any, answer: Answer, expected: tuple[int, str]) -> None:
    google[0].append(answer)
    got = tamis.http.post("/v1/sheets", json={"url": LINK}, headers=tamis.key())
    assert (got.status_code, got.json()["error"]["code"]) == expected


def test_who_can_ask(tamis: Tamis, google: Any) -> None:
    assert tamis.http.post("/v1/sheets", json={"url": LINK}).status_code == 401
    refused = tamis.http.post(
        "/v1/sheets", json={"url": "https://exemple.org"}, headers=tamis.key()
    )
    assert refused.status_code == 422
    assert not google[1]
