"""Vie d'une analyse : envoi, quotas, validation, reprise, résultats et suppression."""

import io
import json
import subprocess
import sys
import threading
import time
import zipfile
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import duckdb
import openpyxl
import pytest
from helpers import Tamis
from tamis_api import dispatcher as dispatching
from tamis_api import jobs as receiving
from tamis_api.security import RateLimiter
from tamis_api.storage import LocalStorage

DATASETS = Path(__file__).parents[2] / "datasets"


def state(tamis: Tamis, headers: dict[str, str], job: str) -> dict[str, Any]:
    answer = tamis.http.get(f"/v1/jobs/{job}", headers=headers)
    assert answer.status_code == 200, answer.text
    return dict(answer.json())


def error(answer: Any) -> tuple[int, str]:
    return answer.status_code, answer.json()["error"]["code"]


def test_automatic_analysis(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    sent = tamis.send(awa, sales, mode="auto", objective="Quelle ville vend le mieux ?")
    assert sent.status_code == 202
    job = sent.json()
    assert sent.headers["location"] == f"/v1/jobs/{job['id']}"
    assert (job["status"], job["position"], job["file"]["name"]) == ("queued", 1, "ventes.csv")
    assert error(tamis.http.get(f"/v1/jobs/{job['id']}/result", headers=awa)) == (
        409,
        "wrong_state",
    )

    tamis.work()
    done = state(tamis, awa, job["id"])
    assert (done["status"], done["step"], done["rows"]) == ("completed", "export", 241)
    assert 0 < done["quality"]["before"] <= done["quality"]["after"] <= 100
    result = tamis.http.get(f"/v1/jobs/{job['id']}/result", headers=awa).json()
    assert result["source"]["name"] == "ventes.csv"
    assert result["corrections"]["pending"] > 0
    assert any("Korhogo" in d["title"] for d in result["decisions"]), result["decisions"]


def test_review_goes_through_types_then_corrections(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    url = f"/v1/jobs/{tamis.send(awa, sales).json()['id']}"
    job = url.rsplit("/", 1)[1]

    def answer(**content: Any) -> Any:
        return tamis.http.post(f"{url}/decisions", json=content, headers=awa)

    tamis.work()
    assert state(tamis, awa, job)["waiting_for"] == "types"
    preview = tamis.http.get(f"{url}/preview", headers=awa).json()
    assert [c["type"] for c in preview["columns"][:3]] == ["date", "category", "number"]
    assert preview["columns"][3]["sensitive"]
    assert error(tamis.http.get(f"{url}/corrections", headers=awa)) == (409, "wrong_state")
    assert error(answer(kind="corrections")) == (409, "wrong_state")
    assert answer(kind="types", columns={"Vile": "text"}).status_code == 422
    assert answer(kind="types", columns={"Ville": "couleur"}).status_code == 422
    assert answer(kind="types", sensitive=["Prix"]).status_code == 422
    chosen = {"Téléphone": "text"}
    assert answer(kind="types", columns=chosen, sensitive=["Ville"]).status_code == 202
    assert answer(kind="types").status_code == 409  # déjà répondu

    tamis.work()
    assert state(tamis, awa, job)["waiting_for"] == "corrections"
    preview = tamis.http.get(f"{url}/preview", headers=awa).json()
    assert [bool(c["sensitive"]) for c in preview["columns"]] == [False, True, False, False]
    assert preview["columns"][3]["type"] == "text"
    proposed = tamis.http.get(f"{url}/corrections", headers=awa).json()["corrections"]
    risky = {c["id"]: c for c in proposed if not c["safe"]}
    yes = {id_: {"accept": True} for id_ in risky}
    assert len(yes) >= 3
    refused = answer(kind="corrections", corrections={})
    assert refused.status_code == 422 and "Sans réponse" in refused.text
    assert answer(kind="corrections", corrections=yes | {"x": {"accept": True}}).status_code == 422
    wrong = yes | {"duplicates": {"accept": True, "method": "magie"}}
    assert answer(kind="corrections", corrections=wrong).status_code == 422
    assert answer(kind="corrections", corrections=yes).status_code == 202

    tamis.work()
    done = state(tamis, awa, job)
    assert (done["status"], done["rows"]) == ("completed", 241)
    result = tamis.http.get(f"{url}/result", headers=awa).json()
    assert result["rows"] == 240  # le doublon accepté est retiré
    assert {e["status"] for e in result["corrections"]["journal"]} == {"applied"}


def test_sheets(tamis: Tamis, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("tamis_api.jobs.MAX_WAITING", 5)
    book = openpyxl.Workbook()
    for sheet, start in ((book.active, 0), (book.create_sheet("Février"), 500)):
        sheet.append(["Produit", "Prix"])
        for i in range(30):
            sheet.append([f"P{i % 4}", start + i])
    file = io.BytesIO()
    book.save(file)
    awa, content = tamis.key(), file.getvalue()

    job = tamis.send(awa, content, name="a.xlsx").json()["id"]
    tamis.work()
    assert state(tamis, awa, job)["waiting_for"] == "sheet"
    preview = tamis.http.get(f"/v1/jobs/{job}/preview", headers=awa).json()
    assert preview["sheets"] == ["Sheet", "Février"]
    url = f"/v1/jobs/{job}/decisions"
    bad = tamis.http.post(url, json={"kind": "sheet", "sheet": "Mars"}, headers=awa)
    assert bad.status_code == 422 and "Février" in bad.text
    good = tamis.http.post(url, json={"kind": "sheet", "sheet": "Février"}, headers=awa)
    assert good.status_code == 202
    first = tamis.send(awa, content, mode="auto").json()["id"]
    named = tamis.send(awa, content, mode="auto", sheet="Février").json()["id"]
    unknown = tamis.send(awa, content, mode="auto", sheet="Mars").json()["id"]
    tamis.work()
    assert state(tamis, awa, job)["waiting_for"] == "types"
    for id_, sheet in ((job, "Février"), (first, "Sheet"), (named, "Février")):
        shown = tamis.http.get(f"/v1/jobs/{id_}/preview", headers=awa).json()
        assert shown["sheet"] == sheet
    failed = state(tamis, awa, unknown)
    assert (failed["status"], failed["error"]["code"]) == ("failed", "unknown_sheet")


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        (b"", (422, "empty_file")),
        (b"%PDF-1.7 ...", (415, "unsupported")),
        (b"PK\x03\x04 pas une archive", (415, "damaged")),
        (b"<html></html>", (415, "unsupported")),
        (b"a,b\n" + b"1,2\n" * 2_700_000, (413, "too_large")),
    ],
)
def test_refused_files_cost_nothing(
    tamis: Tamis, content: bytes, expected: tuple[int, str]
) -> None:
    awa = tamis.key()
    assert error(tamis.send(awa, content)) == expected
    assert tamis.http.get("/v1/me", headers=awa).json()["used_today"] == 0
    assert not list(tamis.folder.glob("jobs/*"))


def test_invalid_fields(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    answer = tamis.send(awa, sales, mode="vite", couleur="bleu", objective="x" * 501)
    assert answer.status_code == 422
    fields = {f["field"]: f["message"] for f in answer.json()["error"]["fields"]}
    assert fields.keys() == {"mode", "couleur", "objective"}
    assert "review" in fields["mode"]
    missing = tamis.http.post("/v1/jobs", headers=awa, data={"mode": "auto"})
    assert missing.status_code == 422
    # Un nom piégé n'est jamais un chemin, et les caractères de contrôle disparaissent.
    odd = tamis.send(awa, sales, name="../../e\x07tc/passwd", objective="a\0b").json()
    assert (odd["file"]["name"], odd["objective"]) == ("passwd", "ab")


def test_quota_is_exact_when_requests_are_simultaneous(
    tamis: Tamis, sales: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("tamis_api.jobs.MAX_QUEUED", 100)
    monkeypatch.setattr("tamis_api.jobs.MAX_WAITING", 100)
    awa = tamis.key(quota=5)
    with ThreadPoolExecutor(6) as pool:
        answers = list(pool.map(lambda _: tamis.send(awa, sales), range(12)))
    codes = sorted(a.status_code for a in answers)
    assert codes == [202] * 5 + [429] * 7
    refused = next(a for a in answers if a.status_code == 429)
    assert error(refused) == (429, "quota_reached")
    assert 0 < int(refused.headers["retry-after"]) <= 86_401
    assert len(list(tamis.folder.glob("jobs/*"))) == 5  # aucun fichier abandonné
    # Supprimer ne rend pas de crédit.
    job = tamis.http.get("/v1/jobs", headers=awa).json()["items"][0]["id"]
    assert tamis.http.delete(f"/v1/jobs/{job}", headers=awa).status_code == 204
    assert tamis.send(awa, sales).status_code == 429


def test_same_request_sent_twice(tamis: Tamis, sales: bytes) -> None:
    awa, koffi = tamis.key("Awa"), tamis.key("Koffi")
    with ThreadPoolExecutor(6) as pool:
        answers = list(pool.map(lambda _: tamis.send(awa, sales, key="envoi-1"), range(8)))
    assert sorted(a.status_code for a in answers) == [200] * 7 + [202]
    assert len({a.json()["id"] for a in answers}) == 1
    assert tamis.http.get("/v1/me", headers=awa).json()["used_today"] == 1
    assert len(list(tamis.folder.glob("jobs/*"))) == 1
    changed = tamis.send(awa, sales, key="envoi-1", mode="auto")
    assert error(changed) == (409, "idempotency_conflict")
    assert tamis.send(koffi, sales, key="envoi-1").status_code == 202


def test_queue_is_limited(tamis: Tamis, sales: bytes) -> None:
    awa, koffi = tamis.key("Awa"), tamis.key("Koffi")
    ben = tamis.key("Ben")
    jobs = [tamis.send(awa, sales, mode="auto").json() for _ in range(3)]
    # Une seule clé ne remplit pas la file.
    assert error(tamis.send(awa, sales)) == (429, "server_busy")
    assert tamis.http.get("/v1/me", headers=awa).json()["used_today"] == 3
    jobs += [tamis.send(koffi, sales, mode="auto").json() for _ in range(2)]
    assert [j["position"] for j in jobs] == [1, 2, 3, 4, 5]
    assert error(tamis.send(ben, sales)) == (429, "server_busy")
    assert tamis.http.get("/v1/me", headers=ben).json()["used_today"] == 0


def test_answers_respect_the_share_of_the_queue(tamis: Tamis, sales: bytes) -> None:
    """Des analyses en pause, puis validées toutes ensemble, ne bloquent pas les autres clients."""
    awa, waiting = tamis.key(), []
    for _ in range(4):
        waiting.append(tamis.send(awa, sales).json()["id"])
        tamis.work()
    body = {"kind": "types", "columns": {}}
    answers = [
        tamis.http.post(f"/v1/jobs/{job}/decisions", headers=awa, json=body) for job in waiting
    ]
    assert [a.status_code for a in answers] == [202, 202, 202, 429]
    assert state(tamis, awa, waiting[3])["status"] == "awaiting_review"  # rien n'est perdu
    tamis.work()
    again = tamis.http.post(f"/v1/jobs/{waiting[3]}/decisions", headers=awa, json=body)
    assert again.status_code == 202


def test_refused_files_are_limited_too(tamis: Tamis) -> None:
    """Un fichier refusé ne coûte pas de crédit, mais sa lecture coûte du temps au serveur."""
    awa, koffi = tamis.key("Awa"), tamis.key("Koffi")
    tamis.app.state.services.per_sender = RateLimiter(2, 3600)
    codes = [tamis.send(awa, b"%PDF-1.7").status_code for _ in range(3)]
    assert codes == [415, 415, 429]
    assert tamis.send(koffi, b"%PDF-1.7").status_code == 415


def test_a_client_sends_one_file_at_a_time(
    tamis: Tamis, sales: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Trois envois lents d'une même clé n'occupent qu'une des trois places."""
    awa, koffi = tamis.key("Awa"), tamis.key("Koffi")
    free, copy = threading.Event(), receiving._copy
    monkeypatch.setattr(receiving, "_copy", lambda file, path: (free.wait(20), copy(file, path)))
    uploads = tamis.app.state.services.uploads
    with ThreadPoolExecutor(4) as pool:
        slow = [pool.submit(tamis.send, awa, sales) for _ in range(3)]
        for _ in range(100):
            if uploads._value < 3:
                break
            time.sleep(0.05)
        time.sleep(0.3)
        assert uploads._value == 2
        other = pool.submit(tamis.send, koffi, sales)
        free.set()
        assert [f.result().status_code for f in [*slow, other]] == [202] * 4


def test_list_is_paginated_without_gap(
    tamis: Tamis, sales: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    awa = tamis.key()
    monkeypatch.setattr("tamis_api.jobs.MAX_WAITING", 5)
    sent = [tamis.send(awa, sales).json()["id"] for _ in range(5)]
    seen: list[str] = []
    cursor = None
    for expected in (2, 2, 1):
        asked = {"limit": 2} | ({"cursor": cursor} if cursor else {})
        page = tamis.http.get("/v1/jobs", params=asked, headers=awa).json()
        assert len(page["items"]) == expected
        seen += [j["id"] for j in page["items"]]
        cursor = page["next"]
    assert cursor is None and seen == sent[::-1]
    assert tamis.http.get("/v1/jobs?cursor=abc", headers=awa).status_code == 422
    assert tamis.http.get("/v1/jobs?limit=1000", headers=awa).status_code == 422


def test_query_matches_the_cleaned_file(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    job = tamis.send(awa, sales, mode="auto").json()["id"]
    tamis.work()
    url = f"/v1/jobs/{job}"
    cube = tamis.http.get(f"{url}/dashboard", headers=awa).json()
    amount = next(m["id"] for m in cube["measures"] if m["label"] == "Montant")
    city = next(d["id"] for d in cube["dimensions"] if d["label"] == "Ville")

    def ask(**content: Any) -> Any:
        return tamis.http.post(f"{url}/query", json=content, headers=awa)

    clean = tamis.folder / "jobs" / job / "clean.parquet"
    with duckdb.connect() as db:
        expected = dict(
            db.execute(
                f"SELECT c1, sum(c2) FROM read_parquet('{clean.as_posix()}')"
                " WHERE month(c0) BETWEEN 3 AND 5 GROUP BY 1"
            ).fetchall()
        )
    got = ask(measure=amount, by=city, start="2025-03-01", end="2025-05-01").json()
    assert {row["key"]: row["value"] for row in got["items"]} == pytest.approx(expected)
    one = ask(measure="rows", by="period", filters={city: ["Korhogo"]}).json()["items"]
    assert len(one) == 12 or sum(r["rows"] for r in one) == 80
    for bad in (
        {"measure": "x"}, {"measure": "rows", "by": "x"}, {"measure": "rows", "start": "hier"},
        {"measure": "rows", "filters": {city: ["Paris"]}},
        {"measure": "rows", "filters": {"x": []}}, {},
    ):  # fmt: skip
        assert ask(**bad).status_code == 422, bad


def test_rows_prove_a_figure(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    job = tamis.send(awa, sales, mode="auto").json()["id"]
    tamis.work()
    url = f"/v1/jobs/{job}"
    cube = tamis.http.get(f"{url}/dashboard", headers=awa).json()
    amount = next(m["id"] for m in cube["measures"] if m["label"] == "Montant")
    city = next(d["id"] for d in cube["dimensions"] if d["label"] == "Ville")

    def ask(headers: dict[str, str] = awa, **content: Any) -> Any:
        return tamis.http.post(f"{url}/rows", json=content, headers=headers)

    chosen = {"filters": {city: ["Korhogo"]}, "start": "2025-03-01", "end": "2025-05-01"}
    figure = tamis.http.post(f"{url}/query", json=chosen | {"measure": amount}, headers=awa)
    page = ask(**chosen, measure=amount, order="high", limit=5).json()
    [shown] = figure.json()["items"]
    assert (page["total"], page["value"]) == (shown["rows"], pytest.approx(shown["value"]))
    assert [c["name"] for c in page["columns"]] == ["Date", "Ville", "Montant"]
    assert page["hidden"] == ["Téléphone"]
    assert "07 01 02" not in json.dumps(page)
    assert len(page["rows"]) == 5
    assert all(row[2] == "Korhogo" for row in page["rows"])
    amounts = [row[3] for row in page["rows"]]
    assert amounts == sorted(amounts, reverse=True)
    second = ask(**chosen, measure=amount, order="high", limit=5, offset=5).json()["rows"]
    assert not {row[0] for row in second} & {row[0] for row in page["rows"]}
    new_year = {"from_day": "2025-01-01", "to_day": "2025-01-01"}  # un mercredi
    assert ask(**new_year).json()["total"] == ask(**new_year, weekday=2).json()["total"] > 0
    assert ask(**new_year, weekday=3).json()["total"] == 0
    for bad in (
        {"measure": "x"}, {"start": "hier"}, {"filters": {"c1": ["Abidjan"]}}, {"weekday": 7},
        {"filters": {"d3": ["07 01 02 10"]}}, {"limit": 1000}, {"offset": -1}, {"from_day": "x"},
        {"filters": {city: ["a"] * 101}},
    ):  # fmt: skip
        assert ask(**bad).status_code == 422, bad
    assert ask(tamis.key("autre")).status_code == 404
    (tamis.folder / "jobs" / job / "rows.parquet").unlink()  # une analyse plus ancienne
    assert ask().json()["error"]["code"] == "no_rows"


def test_downloads(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    job = tamis.send(awa, sales, mode="auto", name='été "2025".csv').json()["id"]
    tamis.work()
    starts = {
        "csv": b"\xef\xbb\xbfDate;Ville", "parquet": b"PAR1", "pdf": b"%PDF", "pptx": b"PK",
        "journal": b"[",
    }  # fmt: skip
    for kind, start in starts.items():
        answer = tamis.http.get(f"/v1/jobs/{job}/files/{kind}", headers=awa)
        assert answer.content.startswith(start), kind
        assert answer.headers["content-disposition"].startswith('attachment; filename="tamis-')
        assert answer.headers["cache-control"] == "no-store"
    assert tamis.http.get(f"/v1/jobs/{job}/files/source", headers=awa).status_code == 422


def test_old_analysis_gets_its_slides(tamis: Tamis, sales: bytes, tmp_path: Path) -> None:
    awa = tamis.key()
    job = tamis.send(awa, sales, mode="auto").json()["id"]
    tamis.work()
    [slides] = tmp_path.glob(f"**/{job}/slides.pptx")
    first = tamis.http.get(f"/v1/jobs/{job}/files/pptx", headers=awa).content
    slides.unlink()  # comme une analyse d'avant cet export
    answer = tamis.http.get(f"/v1/jobs/{job}/files/pptx", headers=awa)
    assert answer.status_code == 200
    assert slides.exists()

    def pages(content: bytes) -> dict[str, bytes]:
        with zipfile.ZipFile(io.BytesIO(content)) as deck:
            return {
                n: deck.read(n) for n in deck.namelist() if n.endswith(".xml") and "/slides/" in n
            }

    assert pages(answer.content) == pages(first) != {}


def test_expired_analysis(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    job = tamis.send(awa, sales, mode="auto").json()
    assert job["expires_at"]
    tamis.work()
    tamis.sql("UPDATE jobs SET expires_at = now() - interval '1 second'")
    assert state(tamis, awa, job["id"])["status"] == "expired"
    for path in ("result", "files/csv", "preview", "dashboard"):
        answer = tamis.http.get(f"/v1/jobs/{job['id']}/{path}", headers=awa)
        assert error(answer) == (410, "expired")


def test_files_never_expire_locally(start: Callable[..., Tamis], sales: bytes) -> None:
    tamis = start(retention_days=None)
    assert tamis.send(tamis.key(), sales).json()["expires_at"] is None


def test_delete_while_running(tamis: Tamis, sales: bytes, monkeypatch: pytest.MonkeyPatch) -> None:
    awa = tamis.key()
    _replace_process(monkeypatch, "import time; print('step import', flush=True); time.sleep(60)")
    job = tamis.send(awa, sales).json()["id"]
    worker = threading.Thread(target=tamis.work)
    worker.start()
    _wait(lambda: tamis.dispatcher._current is not None)
    assert tamis.http.delete(f"/v1/jobs/{job}", headers=awa).status_code == 204
    worker.join(timeout=10)
    assert not worker.is_alive()
    assert tamis.http.get(f"/v1/jobs/{job}", headers=awa).status_code == 404
    assert not list(tamis.folder.glob("jobs/*"))


def test_too_long_or_broken_processing(
    start: Callable[..., Tamis], sales: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    tamis = start(job_seconds=4)
    awa = tamis.key()
    for script, code in (("import time; time.sleep(60)", "timeout"), ("1/0", "internal")):
        _replace_process(monkeypatch, script)
        job = tamis.send(awa, sales).json()["id"]
        tamis.work()
        failed = state(tamis, awa, job)
        assert (failed["status"], failed["error"]["code"]) == ("failed", code)
        assert failed["error"]["message"] == dispatching.MESSAGES[code]


def test_restart_resumes_once_then_gives_up(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    job = tamis.send(awa, sales, mode="auto").json()["id"]
    tamis.sql("UPDATE jobs SET status = 'running', attempts = 1")  # arrêt brutal du serveur
    tamis.work()
    assert state(tamis, awa, job)["status"] == "completed"
    tamis.sql("UPDATE jobs SET status = 'running', attempts = 2, finished_at = NULL")
    tamis.work()
    failed = state(tamis, awa, job)
    assert (failed["status"], failed["error"]["code"]) == ("failed", "interrupted")


def test_each_job_is_taken_once(tamis: Tamis, sales: bytes) -> None:
    for client in (tamis.key("Awa"), tamis.key("Koffi")):
        for _ in range(2):
            tamis.send(client, sales)
    with ThreadPoolExecutor(8) as pool:
        claimed = list(pool.map(lambda _: tamis.dispatcher._claim(), range(8)))
    ids = [job["id"] for job in claimed if job]
    assert len(ids) == len(set(ids)) == 4


def test_an_old_server_cannot_overwrite_the_new_one(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    id_ = tamis.send(awa, sales).json()["id"]
    old = tamis.dispatcher._claim()
    tamis.sql("UPDATE jobs SET attempts = 2")  # repris par un autre serveur
    folder = tamis.folder / "vide"
    folder.mkdir()
    tamis.dispatcher._save(old, folder, {"error": {"code": "timeout"}})
    assert state(tamis, awa, id_)["status"] == "running"


def test_background_loop_survives_an_outage(
    tamis: Tamis, sales: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    awa = tamis.key()
    fetch, broken = LocalStorage.fetch, [True]

    def flaky(self: LocalStorage, *arguments: Any) -> None:
        if broken:
            broken.pop()
            raise ConnectionError("panne du stockage")
        fetch(self, *arguments)

    monkeypatch.setattr(LocalStorage, "fetch", flaky)
    tamis.dispatcher._wake.clear()
    tamis.dispatcher.start()
    job = tamis.send(awa, sales).json()["id"]
    _wait(lambda: state(tamis, awa, job)["status"] == "awaiting_review", seconds=40)


def test_processing_receives_no_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("DATABASE_URL_API", "S3_SECRET_KEY", "RELAY_SECRET"):
        monkeypatch.setenv(name, "secret")
    given = dispatching._harmless_environment()
    assert "secret" not in given.values()
    shown = subprocess.run(  # noqa: S603
        [sys.executable, "-c", "import os, json; print(json.dumps(dict(os.environ)))"],
        env=given, capture_output=True, text=True, check=True,
    )  # fmt: skip
    assert "secret" not in json.loads(shown.stdout).values()


@pytest.mark.skipif(sys.platform != "linux", reason="/proc n'existe que sous Linux")
def test_processing_cannot_read_the_server_secrets() -> None:
    """Le programme qui lit les fichiers ne peut pas retrouver les secrets du serveur dans /proc."""
    child = (
        "import os\n"
        "try: print(open(f'/proc/{os.getppid()}/environ').read())\n"
        "except PermissionError: print('refus')\n"
        "open('/proc/self/oom_score_adj', 'w').write('1000')"
    )
    server = (
        "import subprocess, sys\n"
        "from tamis_api import dispatcher\n"
        "if sys.argv[2] == 'protege': dispatcher._hide_memory()\n"
        "subprocess.run([sys.executable, '-c', sys.argv[1]], env={}, check=True)"
    )

    def seen(mode: str) -> str:
        return subprocess.run(  # noqa: S603
            [sys.executable, "-c", server, child, mode],
            env={"SECRET": "visible"}, capture_output=True, text=True, check=True,
        ).stdout  # fmt: skip

    assert "visible" in seen("ouvert")  # sans protection, le secret se lit
    assert seen("protege").strip() == "refus"


@pytest.mark.parametrize("name", ["consultations.xlsx", "notes.csv", "livraisons.csv"])
def test_other_datasets(tamis: Tamis, name: str) -> None:
    awa = tamis.key()
    content = (DATASETS / name).read_bytes()
    job = tamis.send(awa, content, name=name, mode="auto").json()["id"]
    tamis.work()
    assert state(tamis, awa, job)["status"] == "completed"


Popen = subprocess.Popen


def _replace_process(monkeypatch: pytest.MonkeyPatch, script: str) -> None:

    def fake(_: list[str], **options: Any) -> Any:
        return Popen([sys.executable, "-c", script], **options)

    monkeypatch.setattr(dispatching.subprocess, "Popen", fake)


def _wait(condition: Callable[[], bool], seconds: float = 10) -> None:
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "trop long"
        time.sleep(0.2)
