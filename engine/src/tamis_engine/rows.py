"""Les lignes derrière un chiffre : celles que le tableau de bord a comptées, et leur total."""

# ruff: noqa: S608 (seuls des noms c0, c1… et des mots fixes entrent dans le SQL)
import datetime as dt
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from tamis_engine.database import connect

MAX_PAGE = 200
MEMORY = "64MB"  # l'API lit ici elle-même : le fichier est petit, sa mémoire aussi


class UnknownField(Exception):
    """Une mesure ou une colonne que ce fichier n'a pas."""

    def __init__(self, field: str) -> None:
        super().__init__(field)
        self.field = field


def _text(columns: Mapping[str, dict[str, Any]], id_: str) -> str:
    """La valeur telle qu'elle s'écrit dans les graphiques."""
    if columns[id_]["type"] == "boolean":
        return f"CASE WHEN {id_} THEN 'Oui' WHEN NOT {id_} THEN 'Non' END"
    return id_


def find_rows(
    path: Path,
    cube: Mapping[str, Any],
    *,
    filters: Mapping[str, Sequence[str | None]] | None = None,
    between: tuple[str, str] | None = None,
    days: tuple[dt.date | None, dt.date | None] = (None, None),
    weekday: int | None = None,
    hour: int | None = None,
    measure: str = "rows",
    order: str = "file",
    offset: int = 0,
    limit: int = 50,
) -> dict[str, Any]:
    """« total » : lignes trouvées. « value » : la mesure calculée sur elles, à comparer au chiffre
    affiché. Les noms de colonnes viennent du cube : aucun texte reçu n'entre dans le SQL."""
    columns = {c["id"]: c for c in cube["rows"]["columns"]}
    dimensions = {d["id"]: d for d in cube["dimensions"]}
    where, parameters = ["true"], []
    for name, values in (filters or {}).items():
        column = f"c{name[1:]}"
        if not re.fullmatch(r"d\d+", name) or column not in columns:
            raise UnknownField(name)
        text = _text(columns, column)
        listed = dimensions.get(name)
        choices = []
        for value in values:
            if value is None:
                choices.append(f"{column} IS NULL")
            elif listed and listed["others"] and value == listed["values"][-1]["label"]:
                named = [v["label"] for v in listed["values"][:-1]]
                marks = ", ".join("?" * len(named))
                choices.append(f"({column} IS NOT NULL AND {text} NOT IN ({marks}))")
                parameters += named
            else:
                choices.append(f"{text} = ?")
                parameters.append(value)
        if choices:
            where.append(f"({' OR '.join(choices)})")
    if between:
        where.append(f"date_trunc('{_unit(cube['period'])}', t)::DATE BETWEEN ? AND ?")
        parameters += [dt.date.fromisoformat(d) for d in between]
    for sign, day in zip((">=", "<="), days, strict=True):
        if day:
            where.append(f"t {sign} ?")
            parameters.append(day)
    if weekday is not None:
        where.append(f"isodow(t) = {int(weekday) + 1}")
    if hour is not None:
        where.append(f"h = {int(hour)}")

    cell, role, wanted = _measured(cube, columns, measure)
    total = f"sum({cell})" if role == "sum" else f"avg({cell})"
    ranking = {"high": f"{cell} DESC NULLS LAST, n", "low": f"{cell} ASC NULLS LAST, n"}
    if measure == "rows":
        # Toutes les lignes valent un ; « ORDER BY 1 » désignerait la première colonne.
        ranking = {}
    kept = ", ".join(["n", *columns])
    source = f"FROM read_parquet(?) WHERE {' AND '.join(where)}"
    head = [*wanted, str(path), *parameters]
    with connect(path.parent / "tmp", MEMORY) as db:
        count, filled, value = db.execute(
            f"SELECT count(*), count({cell}), {total} {source}", [*wanted, *head]
        ).fetchall()[0]
        found = db.execute(
            f"SELECT {kept} {source} ORDER BY {ranking.get(order, 'n')}"
            f" LIMIT {min(max(limit, 1), MAX_PAGE)} OFFSET {max(offset, 0)}",
            [str(path), *parameters, *(wanted if order in ranking else [])],
        ).fetchall()
    return {
        "total": count,
        "filled": filled,
        "value": value,
        "rows": [
            [cell.isoformat() if isinstance(cell, dt.date) else cell for cell in row]
            for row in found
        ],
    }


def _unit(period: str | None) -> str:
    if period not in ("day", "week", "month", "year"):
        raise UnknownField("period")
    return period


def _measured(
    cube: Mapping[str, Any], columns: Mapping[str, dict[str, Any]], measure: str
) -> tuple[str, str, list[str]]:
    """Le calcul d'une mesure sur une ligne, son rôle, et la valeur suivie s'il y en a une."""
    if measure == "rows":
        return "1", "sum", []
    known = next((m for m in cube["measures"] if m["id"] == measure), None)
    column = "c" + measure[1:].split("_")[0]
    if known is None or column not in columns:
        raise UnknownField(measure)
    if known["value"] is not None:
        return f"({column} = ?)::INTEGER", "rate", [known["value"]]
    return f"{column}::DOUBLE", known["role"], []
