"""Prévisions : la marge annoncée est tenue, et rien n'est prévu quand le passé ne le permet pas."""

import datetime as dt
import json
import math
import random
from pathlib import Path
from typing import Any

import pytest
from tamis_engine.forecast import RHYTHMS, Forecast, forecast
from tamis_engine.pipeline import complete, prepare

MONTH = RHYTHMS["month"]


@pytest.mark.parametrize("kind", ["level", "trend", "season"])
def test_eight_times_out_of_ten(kind: str) -> None:
    """La promesse écrite sur le site, vérifiée sur des séries dont on connaît la suite."""
    r = random.Random(7)
    hits = total = 0
    for _ in range(150):
        values = [
            200
            + (4 * i if kind == "trend" else 0)
            + (40 * math.sin(math.pi * i / 6) if kind == "season" else 0)
            + r.gauss(0, 12)
            for i in range(33)
        ]
        found = forecast(values[:30], MONTH)
        assert isinstance(found, Forecast)
        for h in range(3):
            total += 1
            hits += abs(values[30 + h] - found.values[h]) <= found.margins[h]
    assert 0.72 <= hits / total <= 0.9


def test_the_right_method_is_kept() -> None:
    r = random.Random(1)
    week = [100 + (80 if i % 7 == 5 else 0) + r.gauss(0, 5) for i in range(70)]
    found = forecast(week, RHYTHMS["day"])
    assert isinstance(found, Forecast)
    assert found.method == "season"
    assert found.values[5] > 160 > 120 > found.values[4]  # le samedi seulement
    rising = forecast([100 + 5 * i + r.gauss(0, 3) for i in range(20)], MONTH)
    assert isinstance(rising, Forecast)
    assert rising.method == "trend"
    assert rising.values[2] > rising.values[0] > 190


def test_margins_never_shrink() -> None:
    r = random.Random(2)
    found = forecast([50 + r.gauss(0, 5) for _ in range(24)], MONTH)
    assert isinstance(found, Forecast)
    assert list(found.margins) == sorted(found.margins)


def test_no_forecast_without_reason() -> None:
    r = random.Random(3)
    assert forecast([1.0, 2.0] * 5, MONTH) == "short"
    assert forecast([7.0] * 20, MONTH) == "flat"
    assert forecast([r.gauss(0, 50) for _ in range(30)], MONTH) == "erratic"


def sales(folder: Path, months: int) -> dict[str, Any]:
    r = random.Random(5)
    lines = ["Date;Ville;Montant;Livré"]
    day = dt.date(2024, 1, 1)
    end = dt.date(2024 + months // 12, months % 12 + 1, 10)  # le dernier mois est entamé
    while day <= end:
        for _ in range(4):
            amount = 1000 + 2 * (day - dt.date(2024, 1, 1)).days + r.gauss(0, 100)
            town, done = r.choice(["Abidjan", "Bouaké"]), r.choice(["oui", "oui", "non"])
            lines.append(f"{day:%d/%m/%Y};{town};{round(amount)};{done}")
        day += dt.timedelta(1)
    source = folder / "ventes.csv"
    source.write_text("\n".join(lines), encoding="utf-8")
    complete(folder, prepare(source, folder), None, name="ventes.csv")
    cube: dict[str, Any] = json.loads((folder / "cube.json").read_text("utf-8"))
    return cube


def test_a_whole_file(tmp_path: Path) -> None:
    cube = sales(tmp_path, 18)
    found = cube["forecast"]
    assert found["unit"] == "month"
    assert found["periods"] == len(found["starts"]) == 18  # le mois entamé n'est pas un passé
    assert found["started"] is True
    assert found["ahead"] == ["2025-07-01", "2025-08-01", "2025-09-01"]
    measures = {m["label"]: m for m in found["measures"]}
    assert list(measures)[0] == "Nombre de lignes"
    amount = measures["Montant"]
    assert len(amount["series"]) == 18
    for value, low, high in amount["points"]:
        assert low < value < high
        assert value > amount["series"][0]
    rate = measures["Livré"]
    assert all(0 <= low <= value <= high <= 1 for value, low, high in rate["points"])


def test_a_short_file_says_why(tmp_path: Path) -> None:
    found = sales(tmp_path, 9)["forecast"]
    assert {m.get("reason") for m in found["measures"]} == {"short"}
    assert found["needed"] == 12


def test_a_file_without_dates(tmp_path: Path) -> None:
    source = tmp_path / "notes.csv"
    lines = [f"{'AB'[i % 2]};{i % 20}" for i in range(80)]
    source.write_text("Classe;Note\n" + "\n".join(lines))
    complete(tmp_path, prepare(source, tmp_path), None, name="notes.csv")
    assert json.loads((tmp_path / "cube.json").read_text("utf-8"))["forecast"] is None
