"""Suivre une décision : un effet réel se voit, le hasard et une hausse générale ne trompent pas."""

import datetime as dt
import json
import random
from pathlib import Path
from typing import Any

import duckdb
import pytest
from tamis_engine.cleaning import Decision
from tamis_engine.followup import baseline, check, expected
from tamis_engine.pipeline import complete, prepare

COLUMNS = "Date;Ville;Produit;Marge;Livraison"


def sales(
    folder: Path, name: str, start: dt.date, days: int, *, soap: float = -4000,
    others: float = 7000, late: float = 0.4, rows: int = 900, seed: int = 1, drop: str = "",
) -> dict[str, Any]:  # fmt: skip
    """Un fichier passé dans le vrai moteur : son résultat et ses mesures à suivre."""
    r = random.Random(seed)
    lines = [COLUMNS]
    for _ in range(rows):
        product = r.choice([p for p in ("Savon", "Riz", "Café", "Lait") if p != drop])
        city = r.choice(["Abidjan", "Bouaké", "Korhogo"])
        margin = r.gauss(soap if product == "Savon" else others, 2500)
        delayed = r.random() < (late if city == "Korhogo" else 0.1)
        day = start + dt.timedelta(r.randrange(days))
        state = "En retard" if delayed else "À l'heure"
        lines.append(f"{day:%d/%m/%Y};{city};{product};{margin:.0f};{state}")
    path = folder / f"{name}.csv"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    work = folder / name
    work.mkdir()
    prepared = prepare(path, work)
    answers = {c.id: Decision(True) for c in prepared.corrections if not c.safe}
    complete(work, prepared, answers, name=path.name)
    return {
        part: json.loads((work / f"{part}.json").read_text("utf-8"))
        for part in ("result", "tracks")
    }


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("suivi")


@pytest.fixture(scope="module")
def year(folder: Path) -> dict[str, Any]:
    return sales(folder, "annee", dt.date(2025, 1, 1), 365)


@pytest.fixture(scope="module")
def soap(year: dict[str, Any]) -> dict[str, Any]:
    return target(year, "Savon")


def target(year: dict[str, Any], segment: str) -> dict[str, Any]:
    [decision] = [d for d in year["result"]["decisions"] if d["filter"]["value"] == segment]
    found = baseline(year["tracks"], decision["filter"])
    assert found is not None
    return found


SINCE = dt.date(2026, 1, 1)


def test_the_starting_point_is_the_one_shown(year: dict[str, Any], soap: dict[str, Any]) -> None:
    [decision] = [d for d in year["result"]["decisions"] if d["filter"]["value"] == "Savon"]
    [finding] = [f for f in year["result"]["findings"] if f["id"] == decision["finding"]]
    figures = {f["id"]: f for f in finding["figures"]}
    assert soap["group"]["mean"] == pytest.approx(figures["mean"]["value"])
    assert soap["rest"]["mean"] == pytest.approx(figures["rest"]["value"])
    assert (soap["group"]["n"], soap["text"]) == (figures["rows"]["value"], figures["mean"]["text"])
    assert expected(soap) == decision["follow"] == 1
    assert expected(target(year, "Korhogo")) == -1  # moins de retards


def test_a_decision_without_a_group_is_not_followed(year: dict[str, Any]) -> None:
    where = {"measure": "rows", "dimension": None, "value": None, "period": None}
    assert baseline(year["tracks"], where) is None


def test_a_real_effect_is_seen(folder: Path, year: dict[str, Any], soap: dict[str, Any]) -> None:
    after = sales(folder, "reussi", dt.date(2026, 1, 1), 60, soap=3000, late=0.1, seed=2)
    found = check(soap, 1, SINCE, after["tracks"])
    assert found is not None
    assert (found["state"], found["shared"]) == ("better", False)
    assert "« Savon » : de −" in found["text"]
    assert any("n'a pas suivi" in note for note in found["notes"])
    assert "pas une preuve" in found["notes"][-1]
    # Le même changement, si l'on espérait l'inverse.
    opposite = check(soap, -1, SINCE, after["tracks"])
    assert opposite is not None and opposite["state"] == "worse"
    late = check(target(year, "Korhogo"), -1, SINCE, after["tracks"])
    assert late is not None and late["state"] == "better"


def test_a_general_rise_is_not_a_success(folder: Path, soap: dict[str, Any]) -> None:
    after = sales(folder, "partout", dt.date(2026, 1, 1), 60, soap=-1000, others=10000, seed=3)
    found = check(soap, 1, SINCE, after["tracks"])
    assert found is not None
    assert (found["state"], found["shared"]) == ("better", True)
    assert any("sans doute pour rien" in note for note in found["notes"])


def test_chance_rarely_fools_it(soap: dict[str, Any], year: dict[str, Any]) -> None:
    """Sans aucun changement, moins d'un suivi sur vingt doit annoncer un effet."""
    r = random.Random(5)
    group, fooled = soap["group"], 0
    [d] = [d for d in year["tracks"]["dimensions"] if d["label"] == "Produit"]
    [m] = [m for m in year["tracks"]["measures"] if m["label"] == "Marge"]
    for _ in range(300):
        cells = []
        for i, name in enumerate(d["values"]):
            base = group if name == "Savon" else soap["rest"]
            drawn = [r.gauss(base["mean"], base["var"] ** 0.5) for _ in range(60)]
            mean = sum(drawn) / 60
            cells.append(["2026-01-01", i, [60, mean, sum((x - mean) ** 2 for x in drawn) / 59]])
        tracks = {
            "start": "2026-01-01", "end": "2026-01-31", "measures": [m],
            "dimensions": [{**d, "cells": cells}],
        }  # fmt: skip
        found = check(soap, 1, SINCE, tracks)
        assert found is not None
        fooled += found["state"] != "stable"
    assert fooled <= 15


def test_only_the_lines_after_the_decision_count(folder: Path, soap: dict[str, Any]) -> None:
    """Un fichier qui s'allonge : les lignes déjà vues ne cachent pas l'effet."""
    longer = sales(folder, "allonge", dt.date(2025, 10, 1), 100, soap=-4000, seed=4)
    early = check(soap, 1, dt.date(2026, 2, 1), longer["tracks"])
    assert early is not None
    assert (early["state"], early["after"]) == ("early", None)
    assert "01/02/2026" in early["text"]
    found = check(soap, 1, SINCE, longer["tracks"])
    assert found is not None
    assert found["rows"] < 40 and found["start"] == "2026-01-01"
    assert found["state"] == "few"


def test_a_stopped_product(folder: Path, soap: dict[str, Any]) -> None:
    after = sales(folder, "arret", dt.date(2026, 1, 1), 60, seed=6, drop="Savon")
    found = check(soap, 1, SINCE, after["tracks"])
    assert found is not None
    assert (found["state"], found["after"]) == ("gone", None)
    assert "tout le fichier : de" in found["text"]


def test_another_file_says_nothing(soap: dict[str, Any], year: dict[str, Any]) -> None:
    tracks = json.loads(json.dumps(year["tracks"]).replace('"Produit"', '"Élève"'))
    assert check(soap, 1, SINCE, tracks) is None
    euros = json.loads(json.dumps(year["tracks"]))
    for m in euros["measures"]:
        m["unit"] = "eur"
    assert check(soap, 1, SINCE, euros) is None


def test_a_file_without_dates(soap: dict[str, Any], year: dict[str, Any]) -> None:
    tracks = json.loads(json.dumps(year["tracks"]))
    tracks["start"] = tracks["end"] = None
    for d in tracks["dimensions"]:
        for cell in d["cells"]:
            cell[0] = None
    found = check(soap, 1, SINCE, tracks)
    assert found is not None
    assert (found["state"], found["start"]) == ("stable", None)
    assert any("pas de date" in note for note in found["notes"])


def test_a_status_that_vanished_is_zero(year: dict[str, Any]) -> None:
    """Plus aucun retard : la part passe à 0 %, elle ne devient pas introuvable."""
    tracks = json.loads(json.dumps(year["tracks"]).replace('"En retard"', '"Reporté"'))
    for d in tracks["dimensions"]:
        for cell in d["cells"]:
            cell[0] = "2026-03-01"
    found = check(target(year, "Korhogo"), -1, SINCE, tracks | {"start": "2026-03-01"})
    assert found is not None
    assert (found["after"], found["state"]) == (0, "better")


def test_tracks_hold_every_line(folder: Path, year: dict[str, Any]) -> None:
    clean = (folder / "annee" / "clean.parquet").as_posix()
    with duckdb.connect() as db:
        rows = db.execute(f"SELECT count(*), avg(c3) FROM '{clean}'").fetchall()[0]  # noqa: S608
    tracks = year["tracks"]
    place = [m["label"] for m in tracks["measures"]].index("Marge")
    [product] = [d for d in tracks["dimensions"] if d["label"] == "Produit"]
    cells = [cell[2][3 * place : 3 * place + 2] for cell in product["cells"]]
    count = sum(n for n, _ in cells)
    assert count == rows[0]
    assert sum(n * mean for n, mean in cells) / count == pytest.approx(rows[1])
