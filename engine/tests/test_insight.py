"""Comprendre un fichier : les parts, les jours, les ruptures et les lignes derrière un chiffre."""

import datetime as dt
import json
import random
from pathlib import Path
from typing import Any

import duckdb
import pytest
from tamis_engine.cleaning import Decision
from tamis_engine.filters import aggregate, shown
from tamis_engine.pipeline import complete, prepare
from tamis_engine.rows import UnknownField, find_rows
from tamis_engine.stats import shift

DATASETS = Path(__file__).parents[2] / "datasets"


def run(folder: Path, source: Path, **choices: Any) -> dict[str, Any]:
    prepared = prepare(source, folder, **choices)
    answers = {c.id: Decision(True) for c in prepared.corrections if not c.safe}
    complete(folder, prepared, answers, name=source.name)
    cube: dict[str, Any] = json.loads((folder / "cube.json").read_text("utf-8"))
    return cube


def write(folder: Path, lines: list[list[object]]) -> Path:
    path = folder / "essai.csv"
    path.write_text("\n".join(";".join(map(str, line)) for line in lines), encoding="utf-8")
    return path


def shop(folder: Path, days: int = 420, drop: int | None = 250) -> Path:
    """Une boutique : le samedi soir est plein, et Bouaké vend trois fois moins après « drop »."""
    r = random.Random(4)
    lines: list[list[object]] = [["Date", "Ville", "Article", "Client", "Téléphone", "Montant"]]
    start = dt.date(2024, 1, 1)  # un lundi
    for i in range(days):
        day = start + dt.timedelta(i)
        for _ in range(8 if day.weekday() == 5 else 3):
            hour = 18 if day.weekday() == 5 else r.randint(8, 17)
            town = r.choice(["Abidjan", "Bouaké"])
            amount = r.gauss(9000, 900)
            if town == "Bouaké" and drop is not None and i >= drop:
                amount /= 3
            article = f"Article {min(int(r.expovariate(0.06)), 89):02d}"
            lines.append([
                f"{day:%d/%m/%Y} {hour:02d}:{r.randint(0, 59):02d}", town, article,
                f"C{r.randint(1, 200):03d}", f"07{r.randint(10**7, 10**8 - 1)}", round(amount),
            ])  # fmt: skip
    return write(folder, lines)


# --- Ruptures ---


def test_shift_finds_the_right_place() -> None:
    r = random.Random(1)
    values = [r.gauss(100 if i < 30 else 60, 8) for i in range(50)]
    found = shift(values)
    assert found is not None
    assert found.at == 30
    assert found.before == pytest.approx(sum(values[:30]) / 30)
    assert found.after == pytest.approx(sum(values[30:]) / 20)
    assert found.p < 1e-6


def test_shift_ignores_what_is_not_a_level() -> None:
    r = random.Random(2)
    assert shift([5.0] * 30) is None
    assert shift([float(i) for i in range(30)]) is None  # une progression régulière
    assert shift([10.0] * 6) is None  # trop court
    spike = [r.gauss(10, 1) for _ in range(30)]
    spike[28] = 500  # une seule période très forte
    found = shift(spike)
    assert found is None or found.p > 0.01


def test_shift_rarely_cries_wolf() -> None:
    r = random.Random(3)
    alerts = 0
    for i in range(1200):
        size = (16, 24, 52)[i % 3]
        slope = (i % 2) * 8 / size
        found = shift([10 + slope * x + r.gauss(0, 1) for x in range(size)])
        alerts += found is not None and found.p < 0.01
    assert alerts <= 12


def test_break_is_named_and_dated(tmp_path: Path) -> None:
    cube = run(tmp_path, shop(tmp_path))
    breaks = cube["breaks"]
    assert breaks["unit"] == "week"
    town = next(b for b in breaks["found"] if b["value"] == "Bouaké")
    assert town["measure"]["label"] == "Montant"
    at = dt.date.fromisoformat(breaks["starts"][town["at"]])
    assert abs((at - (dt.date(2024, 1, 1) + dt.timedelta(250))).days) <= 7
    assert -72 < town["percent"] < -60
    # Abidjan n'a pas bougé : rien n'est annoncé pour elle.
    assert all(b["value"] != "Abidjan" for b in breaks["found"])


def test_no_break_without_one(tmp_path: Path) -> None:
    breaks = run(tmp_path, shop(tmp_path, drop=None))["breaks"]
    assert breaks["found"] == []
    assert len(breaks["main"]["series"]) == len(breaks["starts"])


# --- Parts, jours et heures ---


def test_shares_days_and_hours_match_the_file(tmp_path: Path) -> None:
    source = shop(tmp_path)
    cube = run(tmp_path, source)
    clean = f"read_parquet('{(tmp_path / 'clean.parquet').as_posix()}')"
    with duckdb.connect() as db:
        parts = {s["label"]: s for s in cube["shares"]}
        # Trop de valeurs pour les graphiques, mais c'est là que la liste sert le plus.
        assert parts["Article"]["wide"] is True
        assert "Téléphone" not in parts
        money = next(m for m in parts["Article"]["measures"] if m["id"] == "m5")
        ranked = db.execute(
            f"SELECT c2, sum(c5) FROM {clean} WHERE c5 IS NOT NULL GROUP BY 1 ORDER BY 2 DESC"  # noqa: S608
        ).fetchall()
        assert [name for name, _ in money["top"]] == [name for name, _ in ranked[:40]]
        total, reached = sum(v for _, v in ranked), sum(v for _, v in ranked[: money["needed"]])
        assert money["total"] == pytest.approx(total)
        assert reached >= 0.8 * total > reached - ranked[money["needed"] - 1][1]

        start = dt.date.fromisoformat(cube["days"]["start"])
        measured = [m["id"] for m in cube["measures"]].index("m5")
        by_day = dict(
            db.execute(f"SELECT c0::DATE, sum(c5) FROM {clean} GROUP BY 1").fetchall()  # noqa: S608
        )
        for i, value in enumerate(cube["days"]["m"][measured]["sum"]):
            assert value == pytest.approx(by_day.get(start + dt.timedelta(i), 0) or 0)

    # Les heures se relisent dans le fichier reçu : le samedi, tout se vend à 18 heures.
    saturday = [row for row in cube["hours"] if row[0] == 5]
    assert [row[1] for row in saturday] == [18]
    assert sum(row[2] for row in cube["hours"]) == sum(cube["days"]["n"])


@pytest.mark.parametrize(
    ("name", "cells", "expected"),
    [
        ("Heure", ["9h15", "14h30", "18h"], {9, 14, 18}),
        ("Heure de vente", ["09:15", "14:30", "18:05"], {9, 14, 18}),
        ("Heures d'absence", ["2", "4", "7"], None),
    ],
)
def test_hour_column(
    tmp_path: Path, name: str, cells: list[str], expected: set[int] | None
) -> None:
    start = dt.date(2025, 1, 1)
    lines: list[list[object]] = [["Date", name, "Montant"]]
    lines += [[start + dt.timedelta(i // 3), cells[i % 3], 100 + i % 17] for i in range(360)]
    hours = run(tmp_path, write(tmp_path, lines))["hours"]
    assert (hours and {row[1] for row in hours}) == expected


def test_a_file_without_dates(tmp_path: Path) -> None:
    lines: list[list[object]] = [["Produit", "Montant"]]
    lines += [[f"P{i % 7}", 10 + i % 13] for i in range(200)]
    cube = run(tmp_path, write(tmp_path, lines))
    assert cube["days"] is cube["hours"] is cube["breaks"] is None
    assert cube["shares"][0]["label"] == "Produit"


# --- Les lignes derrière un chiffre ---


def test_rows_prove_every_number(tmp_path: Path) -> None:
    """Pour quarante sélections au hasard, les lignes montrées redonnent le chiffre affiché."""
    cube = run(tmp_path, DATASETS / "demo.csv")
    path = tmp_path / "rows.parquet"
    r = random.Random(9)
    for _ in range(40):
        measure = r.choice([{"id": "rows", "role": "sum"}, *cube["measures"]])
        filters: dict[str, list[str | None]] = {}
        kept: dict[str, set[int]] = {}
        for d in r.sample(cube["dimensions"], r.randint(0, 2)):
            places = r.sample(range(len(d["values"]) + 1), r.randint(1, 2))
            kept[d["id"]] = set(places)
            labels = [v["label"] for v in d["values"]] + [None]
            filters[d["id"]] = [labels[p] for p in places]
        first, last = sorted(r.sample(range(len(cube["periods"])), 2))
        between = (first, last) if r.random() < 0.5 else None
        group = aggregate(cube, measure["id"], None, kept, between).get(None)
        found = find_rows(
            path, cube, filters=filters, measure=measure["id"], limit=5,
            between=(cube["periods"][between[0]], cube["periods"][between[1]]) if between else None,
        )  # fmt: skip
        assert found["total"] == (group[0] if group else 0)
        if group:
            assert found["value"] == pytest.approx(shown(measure["role"], group))
            assert 0 < found["filled"] <= found["total"]
        assert len(found["rows"]) == min(5, found["total"])


def test_rows_of_the_grouped_values(tmp_path: Path) -> None:
    lines: list[list[object]] = [["Date", "Produit", "Payé", "Montant"]]
    start = dt.date(2025, 1, 1)
    for i in range(900):
        product = "" if i % 50 == 0 else f"P{int((i % 30) ** 1.05):02d}"
        lines.append([start + dt.timedelta(i // 5), product, "oui" if i % 3 else "non", 5 + i % 11])
    cube = run(tmp_path, write(tmp_path, lines))
    path = tmp_path / "rows.parquet"
    d = next(d for d in cube["dimensions"] if d["label"] == "Produit")
    assert d["others"]
    counted = aggregate(cube, "rows", d["id"])
    others = find_rows(path, cube, filters={d["id"]: [d["values"][-1]["label"]]})
    assert others["total"] == counted[len(d["values"]) - 1][0]
    assert find_rows(path, cube, filters={d["id"]: [None]})["total"] == counted[d["empty"]][0]
    paid = next(d for d in cube["dimensions"] if d["label"] == "Payé")
    assert find_rows(path, cube, filters={paid["id"]: ["Oui"]})["total"] == 600
    day = dt.date(2025, 1, 3)
    one = find_rows(path, cube, days=(day, day), order="high", measure="m3", limit=200)
    amounts = [row[-1] for row in one["rows"]]
    assert len(amounts) == 5
    assert amounts == sorted(amounts, reverse=True)
    mondays = find_rows(path, cube, weekday=0, limit=200)
    assert all(dt.date.fromisoformat(row[1]).weekday() == 0 for row in mondays["rows"])


def test_rows_hide_personal_columns(tmp_path: Path) -> None:
    cube = run(tmp_path, shop(tmp_path, days=60))
    assert cube["rows"]["hidden"] == ["Téléphone"]
    assert "Téléphone" not in [c["name"] for c in cube["rows"]["columns"]]
    path = tmp_path / "rows.parquet"
    with duckdb.connect() as db:
        names = [row[0] for row in db.execute(f"DESCRIBE FROM '{path.as_posix()}'").fetchall()]
    assert "c4" not in names
    with pytest.raises(UnknownField):
        find_rows(path, cube, filters={"d4": ["0700000000"]})
    for bad in ("d1 OR 1=1", "n", "d99", "", "d1;"):
        with pytest.raises(UnknownField):
            find_rows(path, cube, filters={bad: ["x"]})
    with pytest.raises(UnknownField):
        find_rows(path, cube, measure="m1)--")
    assert find_rows(path, cube, filters={"d1": ["' OR 1=1 --"]})["total"] == 0
