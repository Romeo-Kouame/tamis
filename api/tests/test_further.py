"""Aller plus loin : réunir des fichiers, refaire une analyse, colonnes calculées, objectifs."""

import io
from typing import Any
from uuid import UUID

import pytest
from helpers import Tamis

type Who = dict[str, str]
MARGIN = {"name": "Marge", "formula": "Montant * 0,3"}


def send(tamis: Tamis, who: Who, files: dict[str, bytes], **fields: str) -> Any:
    listed = [("file", (name, content)) for name, content in files.items()]
    return tamis.http.post("/v1/jobs", headers=who, files=listed, data=fields)


def get(tamis: Tamis, who: Who, url: str) -> Any:
    found = tamis.http.get(url, headers=who)
    assert found.status_code == 200, found.text
    return found.json()


def post(tamis: Tamis, who: Who, url: str, body: Any, status: int = 202) -> Any:
    sent = tamis.http.post(url, json=body, headers=who)
    assert sent.status_code == status, sent.text
    return sent.json()


def months(sales: bytes) -> dict[str, bytes]:
    lines = sales.decode().splitlines()
    return {
        "janvier.csv": "\n".join(lines[:121]).encode(),
        "fevrier.csv": "\n".join([lines[0].upper(), *lines[121:]]).encode(),
    }


def towns() -> bytes:
    return "Ville;Région\nAbidjan;Sud\nBouaké;Centre\nKorhogo;Nord\nMan;Ouest\n".encode()


# --- Réunir ---


def test_two_months_then_one_analysis(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    sent = send(tamis, awa, months(sales))
    assert sent.status_code == 202, sent.text
    job = sent.json()
    assert job["file"]["name"] == "janvier.csv et 1 autre"
    assert job["file"]["bytes"] == sum(map(len, months(sales).values()))
    url = f"/v1/jobs/{job['id']}"
    tamis.work()
    assert get(tamis, awa, url)["waiting_for"] == "assembly"
    plan = get(tamis, awa, f"{url}/preview")["assembly"]
    assert (plan["recommended"], plan["stack"]["rows"]) == ("stack", 241)
    refused = tamis.http.post(
        f"{url}/decisions", json={"kind": "assembly", "mode": "join", "option": "0:0=1:0"},
        headers=awa,
    )  # fmt: skip
    assert refused.status_code == 422
    post(tamis, awa, f"{url}/decisions", {"kind": "assembly", "mode": "stack"})
    tamis.work()
    preview = get(tamis, awa, f"{url}/preview")
    assert preview["columns"][-1]["name"] == "Fichier"
    assert preview["assembled"] == {
        "mode": "stack", "files": ["janvier.csv", "fevrier.csv"], "origin": "Fichier"
    }  # fmt: skip
    post(tamis, awa, f"{url}/decisions", {"kind": "types"})
    tamis.work()
    questions = get(tamis, awa, f"{url}/corrections")["corrections"]
    yes = {q["id"]: {"accept": True} for q in questions if not q["safe"]}
    post(tamis, awa, f"{url}/decisions", {"kind": "corrections", "corrections": yes})
    tamis.work()
    result = get(tamis, awa, f"{url}/result")
    assert result["source"]["assembled"]["mode"] == "stack"
    tamis.http.delete(url, headers=awa)
    assert not list((tamis.folder / "jobs").glob(f"{job['id']}/*"))


def test_a_reference_file_in_automatic_mode(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    sent = send(tamis, awa, {"villes.csv": towns(), "ventes.csv": sales}, mode="auto", ai="false")
    url = f"/v1/jobs/{sent.json()['id']}"
    tamis.work()
    assert get(tamis, awa, url)["status"] == "completed", get(tamis, awa, url)
    assembled = get(tamis, awa, f"{url}/result")["source"]["assembled"]
    assert (assembled["mode"], assembled["files"]) == ("join", ["ventes.csv", "villes.csv"])
    assert assembled["unused"] == 1  # Man


def test_files_without_anything_in_common(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    sent = send(tamis, awa, {"a.csv": sales, "b.csv": b"Pays;Capitale\nMali;Bamako\nTogo;Lome\n"})
    tamis.work()
    job = get(tamis, awa, f"/v1/jobs/{sent.json()['id']}")
    assert (job["status"], job["error"]["code"]) == ("failed", "nothing_in_common")


@pytest.mark.parametrize("bad", [b"", b"%PDF-1.7 rien"])
def test_one_bad_file_refuses_all_and_costs_nothing(tamis: Tamis, sales: bytes, bad: bytes) -> None:
    awa = tamis.key()
    refused = send(tamis, awa, {"bon.csv": sales, "mauvais.csv": bad})
    assert refused.status_code in (415, 422)
    assert "mauvais.csv" in refused.json()["error"]["message"]
    assert get(tamis, awa, "/v1/jobs")["items"] == []
    assert tamis.sql("SELECT count(*) FROM usage_daily") == [(0,)]


def test_limits_on_several_files(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    assert send(tamis, awa, {f"{i}.csv": b"a;b\n1;2\n" for i in range(13)}).status_code == 400
    big = b"a;b\n" + b"1;2\n" * 1_500_000
    assert send(tamis, awa, {"a.csv": big, "b.csv": big}).status_code == 413
    refused = send(tamis, awa, {"a.csv": sales, "b.csv": sales}, sheet="Feuille 1")
    assert refused.status_code == 422


def test_the_same_files_sent_twice(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key() | {"Idempotency-Key": "envoi-1"}
    first = send(tamis, awa, months(sales))
    again = send(tamis, awa, months(sales))
    assert (first.status_code, again.status_code) == (202, 200)
    assert first.json()["id"] == again.json()["id"]
    other = dict(reversed(months(sales).items()))
    assert send(tamis, awa, other).status_code == 409


def workbook(sheets: dict[str, list[list[Any]]]) -> bytes:
    import openpyxl

    book = openpyxl.Workbook()
    book.remove(book.active)
    for name, rows in sheets.items():
        sheet = book.create_sheet(name)
        for row in rows:
            sheet.append(row)
    content = io.BytesIO()
    book.save(content)
    return content.getvalue()


def test_all_the_sheets_of_a_workbook(tamis: Tamis) -> None:
    pytest.importorskip("openpyxl")
    awa = tamis.key()
    rows = [["Ville", "Montant"], *([f"V{i % 3}", 100 + i] for i in range(40))]
    sent = send(tamis, awa, {"annee.xlsx": workbook({"Janvier": rows, "Février": rows})})
    url = f"/v1/jobs/{sent.json()['id']}"
    tamis.work()
    assert get(tamis, awa, f"{url}/preview")["sheets"] == ["Janvier", "Février"]
    post(tamis, awa, f"{url}/decisions", {"kind": "sheet", "all": True})
    tamis.work()
    plan = get(tamis, awa, f"{url}/preview")["assembly"]
    assert [file["name"] for file in plan["files"]] == ["Janvier", "Février"]
    assert plan["stack"]["rows"] == 80


# --- Refaire ---


def finished(tamis: Tamis, who: Who, sales: bytes) -> str:
    url = f"/v1/jobs/{tamis.send(who, sales, mode='auto', ai='false').json()['id']}"
    tamis.work()
    assert get(tamis, who, url)["status"] == "completed"
    return url


def answers(tamis: Tamis, who: Who, url: str, accept: bool) -> dict[str, Any]:
    questions = get(tamis, who, f"{url}/corrections")["corrections"]
    return {q["id"]: {"accept": accept} for q in questions if not q["safe"]}


def test_undo_and_redo_a_correction(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key(quota=1)
    url = finished(tamis, awa, sales)
    assert get(tamis, awa, f"{url}/result")["rows"] == 241
    # Le fichier n'est ni renvoyé, ni relu, et le quota d'une analyse par jour suffit.
    post(tamis, awa, f"{url}/rerun", {"corrections": answers(tamis, awa, url, True)})
    assert get(tamis, awa, url)["status"] == "queued"
    assert tamis.http.get(f"{url}/result", headers=awa).status_code == 409
    tamis.work()
    job = get(tamis, awa, url)
    assert (job["status"], job["reruns"], job["error"]) == ("completed", 1, None)
    assert get(tamis, awa, f"{url}/result")["rows"] == 240
    post(tamis, awa, f"{url}/rerun", {"corrections": answers(tamis, awa, url, False)})
    tamis.work()
    result = get(tamis, awa, f"{url}/result")
    assert result["rows"] == 241
    assert {e["status"] for e in result["corrections"]["journal"]} == {"applied", "refused"}


def test_a_failed_rerun_keeps_the_old_result(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    url = finished(tamis, awa, sales)
    before = get(tamis, awa, f"{url}/result")
    empty = {"name": "Impossible", "formula": "Montant / 0"}
    body = {"corrections": answers(tamis, awa, url, True), "computed": [empty]}
    post(tamis, awa, f"{url}/rerun", body)
    tamis.work()
    job = get(tamis, awa, url)
    assert (job["status"], job["error"]["code"]) == ("completed", "formula")
    assert "vide partout" in job["error"]["message"]
    assert get(tamis, awa, f"{url}/result") == before
    # Interrompue deux fois : même chose.
    post(tamis, awa, f"{url}/rerun", {"corrections": answers(tamis, awa, url, True)})
    tamis.sql("UPDATE jobs SET status = 'running', attempts = 2")
    tamis.work()
    job = get(tamis, awa, url)
    assert (job["status"], job["error"]["code"]) == ("completed", "interrupted")
    assert get(tamis, awa, f"{url}/result") == before


def test_reruns_are_limited_and_private(tamis: Tamis, sales: bytes) -> None:
    awa, yao = tamis.key(), tamis.key("Yao")
    url = finished(tamis, awa, sales)
    yes = answers(tamis, awa, url, True)
    assert tamis.http.post(f"{url}/rerun", json={}, headers=yao).status_code == 404
    assert tamis.http.post(f"{url}/rerun", json={}, headers=awa).status_code == 422
    wrong = {**yes, "inconnue": {"accept": True}}
    refused = tamis.http.post(f"{url}/rerun", json={"corrections": wrong}, headers=awa)
    assert refused.status_code == 422
    tamis.sql("UPDATE jobs SET reruns = 10")
    refused = tamis.http.post(f"{url}/rerun", json={"corrections": yes}, headers=awa)
    assert (refused.status_code, refused.json()["error"]["code"]) == (409, "too_many_reruns")


# --- Colonnes calculées ---


def test_a_computed_column_from_the_first_analysis(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    url = f"/v1/jobs/{tamis.send(awa, sales, ai='false').json()['id']}"
    tamis.work()
    tried = post(tamis, awa, f"{url}/formulas", {"computed": [
        MARGIN, {"name": "Mois", "formula": "mois(Date)"}, {"name": "x", "formula": "Montan + 1"},
    ]}, 200)  # fmt: skip
    assert tried[0]["examples"][0] == [2, 300]
    assert (tried[0]["kind"], tried[0]["total"]) == ("number", True)
    assert tried[1]["examples"][0] == [2, "janvier"]
    assert "Montan" in tried[2]["message"]
    bad = {"kind": "types", "computed": [{"name": "Ville", "formula": "Montant"}]}
    assert tamis.http.post(f"{url}/decisions", json=bad, headers=awa).status_code == 422
    # Un type changé dans la même réponse compte pour la formule.
    text = {"kind": "types", "columns": {"Montant": "text"}, "computed": [MARGIN]}
    assert tamis.http.post(f"{url}/decisions", json=text, headers=awa).status_code == 422
    answer = {"kind": "types", "computed": [MARGIN], "remember": True}
    post(tamis, awa, f"{url}/decisions", answer)
    tamis.work()
    corrections = answers(tamis, awa, url, True)
    post(tamis, awa, f"{url}/decisions", {"kind": "corrections", "corrections": corrections})
    tamis.work()
    result = get(tamis, awa, f"{url}/result")
    assert result["columns"][-1]["name"] == "Marge"
    csv = tamis.http.get(f"{url}/files/csv", headers=awa).content.decode("utf-8-sig")
    assert csv.splitlines()[0].endswith(";Marge")
    # Le mois suivant, la formule est reproposée, sauf si sa colonne n'est plus un nombre.
    lines = [line.split(b";") for line in sales.splitlines()]
    words = b"\n".join(b";".join([a, b, c.replace(b"1", b"un "), d]) for a, b, c, d in lines)
    for content, expected in ((sales, [MARGIN]), (words, [])):
        url = f"/v1/jobs/{tamis.send(awa, content).json()['id']}"
        tamis.work()
        kept = get(tamis, awa, f"{url}/recipe")["computed"]
        assert [{k: one[k] for k in MARGIN} for one in kept] == expected


def test_formulas_are_only_tried_on_your_own_files(tamis: Tamis, sales: bytes) -> None:
    awa, yao = tamis.key(), tamis.key("Yao")
    url = finished(tamis, awa, sales)
    body = {"computed": [MARGIN]}
    assert tamis.http.post(f"{url}/formulas", json=body, headers=yao).status_code == 404
    many = {"computed": [{"name": f"m{i}", "formula": "Montant"} for i in range(6)]}
    assert tamis.http.post(f"{url}/formulas", json=many, headers=awa).status_code == 422
    tamis.sql("UPDATE jobs SET expires_at = now()")
    assert tamis.http.post(f"{url}/formulas", json=body, headers=awa).status_code == 410


# --- Objectifs ---


def test_goals(tamis: Tamis) -> None:
    awa, yao = tamis.key(), tamis.key("Yao")
    goal = {"measure": "Montant", "per": "month", "target": 5_000_000}
    first = post(tamis, awa, "/v1/goals", goal, 201)
    assert (first["direction"], first["value"]) == (1, None)
    changed = post(tamis, awa, "/v1/goals", {**goal, "target": 6e6}, 201)
    assert changed["id"] == first["id"]  # remplacé, pas ajouté
    late = {"measure": "Statut", "value": "En retard", "per": "file", "direction": -1}
    post(tamis, awa, "/v1/goals", {**late, "target": 0.05}, 201)
    assert [g["target"] for g in get(tamis, awa, "/v1/goals")] == [6e6, 0.05]
    assert get(tamis, yao, "/v1/goals") == []
    assert tamis.http.delete(f"/v1/goals/{first['id']}", headers=yao).status_code == 404
    assert tamis.http.delete(f"/v1/goals/{first['id']}", headers=awa).status_code == 204
    for wrong in ({"target": "beaucoup"}, {"per": "siècle"}, {"measure": ""}, {"target": 1e300}):
        assert tamis.http.post("/v1/goals", json={**goal, **wrong}, headers=awa).status_code == 422


def test_goals_are_limited(tamis: Tamis) -> None:
    awa = tamis.key()
    for i in range(20):
        post(tamis, awa, "/v1/goals", {"measure": f"c{i}", "target": 1}, 201)
    refused = tamis.http.post("/v1/goals", json={"measure": "autre", "target": 1}, headers=awa)
    assert refused.status_code == 409
    assert len(get(tamis, awa, "/v1/goals")) == 20


def test_a_lost_file_stops_the_analysis(tamis: Tamis, sales: bytes) -> None:
    """Un fichier manquant dans le stockage arrête l'analyse proprement."""
    awa = tamis.key()
    job = send(tamis, awa, months(sales)).json()["id"]
    (tamis.folder / "jobs" / str(UUID(job)) / "source-1").unlink()
    tamis.work()
    assert get(tamis, awa, f"/v1/jobs/{job}")["error"]["code"] == "internal"
