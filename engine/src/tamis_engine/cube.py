"""Tableau de bord (F6) : un cube de sommes et d'effectifs, filtrable sans relire les données."""

# ruff: noqa: S608 (seuls des noms internes et des nombres entrent dans le SQL)
from typing import Any

import duckdb

from tamis_engine.analysis import ROWS, Analysis, Dimension, FindingKind, Measure, periods
from tamis_engine.decisions import Conclusion

MAX_DIMENSIONS = 3
MAX_MEASURES = 4
MAX_VALUES = 12
MAX_CELLS = 50_000
MAX_POINTS = 400


def build_cube(
    db: duckdb.DuckDBPyConnection, analysis: Analysis, conclusion: Conclusion
) -> dict[str, Any]:
    """Colonnes parallèles : cells.t[i], cells.d[j][i], cells.n[i], cells.m[k].sum[i]…

    Une case vide d'une catégorie porte l'indice de la valeur « vide » (null dans values).
    """
    dimensions, measures = _choose(analysis, conclusion)
    while True:
        cube = _cells(db, analysis, dimensions, measures)
        if len(cube["cells"]["n"]) <= MAX_CELLS or not dimensions:
            return cube
        dimensions = dimensions[:-1]


def _choose(analysis: Analysis, conclusion: Conclusion) -> tuple[list[Dimension], list[Measure]]:
    """Ce que montrent les décisions d'abord, pour que chaque preuve soit visible."""
    findings = {f.id: f for f in analysis.findings}
    shown = [findings[d.finding] for d in conclusion.decisions]
    known = {m.id for m in analysis.measures}
    measures = [f.measure for f in shown if f.measure.id in known]
    dimensions = [f.dimension for f in shown if f.dimension]
    dimensions += [d for f in shown for d in analysis.dimensions if d.column == f.measure.column]
    return (
        list(dict.fromkeys(dimensions + analysis.dimensions))[:MAX_DIMENSIONS],
        list(dict.fromkeys(measures + analysis.measures))[:MAX_MEASURES],
    )


def _cells(
    db: duckdb.DuckDBPyConnection,
    analysis: Analysis,
    dimensions: list[Dimension],
    measures: list[Measure],
) -> dict[str, Any]:
    described, keys = [], []
    parameters: list[str] = []
    for d in dimensions:
        names = [name for name, _ in d.values]
        kept = names if len(names) <= MAX_VALUES else names[: MAX_VALUES - 1]
        grouped = len(names) - len(kept)
        values = [{"label": name} for name in kept]
        if grouped:
            values.append({"label": f"Autres ({grouped})"})
        whens = " ".join(f"WHEN ? THEN {i}" for i in range(len(kept)))
        # L'indice qui suit la dernière valeur désigne les cases vides.
        empty = len(values)
        keys.append(
            f"CASE WHEN {d.id} IS NULL THEN {empty}"
            f" ELSE CASE {d.id} {whens} ELSE {len(kept)} END END"
        )
        parameters += kept
        described.append(
            {"id": d.id, "label": d.label, "values": values, "empty": empty, "others": grouped}
        )
    unit = analysis.time.unit if analysis.time else None
    time = f"date_trunc('{unit}', t)::DATE" if unit else "NULL::DATE"
    totals = "".join(f", coalesce(sum({m.id}), 0), count({m.id})" for m in measures)
    groups = ", ".join(str(i + 1) for i in range(len(keys) + 1))
    columns = ", ".join([time, *keys])
    rows = db.execute(
        f"SELECT {columns}, count(*){totals} FROM work GROUP BY {groups} ORDER BY {groups}",
        parameters,
    ).fetchall()
    dates = [row[0] for row in rows if row[0] is not None]
    starts = list(periods(min(dates), max(dates), unit)) if dates and unit else []
    index = {start: i for i, start in enumerate(starts)}
    width = len(keys)
    return {
        "version": 1,
        "period": unit,
        "time_label": analysis.time.label if analysis.time else None,
        "periods": [start.isoformat() for start in starts],
        "dimensions": described,
        "measures": [
            {"id": m.id, "label": m.label, "role": m.role.value, "unit": m.unit} for m in measures
        ],
        "cells": {
            "t": [index.get(row[0]) for row in rows],
            "d": [[row[1 + j] for row in rows] for j in range(width)],
            "n": [row[1 + width] for row in rows],
            "m": [
                {
                    "sum": [row[2 + width + 2 * k] for row in rows],
                    "count": [row[3 + width + 2 * k] for row in rows],
                }
                for k in range(len(measures))
            ],
        },
    }


def dashboard(
    db: duckdb.DuckDBPyConnection, analysis: Analysis, cube: dict[str, Any]
) -> dict[str, Any]:
    """Description des indicateurs et des graphiques, lue par le site et par le rapport."""
    ids = [m["id"] for m in cube["measures"]]
    main = ids[0] if ids else ROWS.id
    charts: list[dict[str, Any]] = []
    if cube["period"]:
        charts.append({"type": "line", "measure": main})
    charts += [{"type": "bar", "measure": main, "dimension": d["id"]} for d in cube["dimensions"]]
    charts += [
        {
            "type": "histogram", "measure": s.measure.id, "label": s.measure.label,
            "unit": s.measure.unit, "bins": s.histogram,
        }
        for s in analysis.summaries[:MAX_MEASURES] if s.histogram
    ]  # fmt: skip
    links = [f for f in analysis.findings if f.kind is FindingKind.CORRELATION and f.other]
    if links:
        top = max(links, key=lambda f: abs(f.effect))
        assert top.other is not None  # noqa: S101
        x, y = top.measure, top.other
        rows = db.execute(
            f"SELECT {x.id}, {y.id} FROM work WHERE {x.id} IS NOT NULL AND {y.id} IS NOT NULL"
            f" ORDER BY hash(n), n LIMIT {MAX_POINTS}"
        ).fetchall()
        charts.append(
            {
                "type": "scatter", "finding": top.id, "sample": len(rows) < top.rows,
                "x": {"id": x.id, "label": x.label, "unit": x.unit},
                "y": {"id": y.id, "label": y.label, "unit": y.unit},
                "points": rows,
            }
        )  # fmt: skip
    return {"indicators": [ROWS.id, *ids], "charts": charts}


def aggregate(
    cube: dict[str, Any],
    measure: str,
    by: str | None = None,
    filters: dict[str, set[int]] | None = None,
    between: tuple[int, int] | None = None,
) -> dict[int | None, tuple[int, float, int]]:
    """Référence du calcul fait par le navigateur : clé → (lignes, somme, valeurs remplies)."""
    cells = cube["cells"]
    places = {d["id"]: j for j, d in enumerate(cube["dimensions"])}
    ids = [m["id"] for m in cube["measures"]]
    values = cells["m"][ids.index(measure)] if measure in ids else None
    keys = cells["t"] if by == "t" else cells["d"][places[by]] if by else None
    result: dict[int | None, tuple[int, float, int]] = {}
    for i, rows in enumerate(cells["n"]):
        t = cells["t"][i]
        if between and (t is None or not between[0] <= t <= between[1]):
            continue
        if any(cells["d"][places[d]][i] not in kept for d, kept in (filters or {}).items()):
            continue
        key = keys[i] if keys else None
        n, total, count = result.get(key, (0, 0.0, 0))
        if values is None:  # nombre de lignes
            result[key] = (n + rows, total + rows, count + rows)
        else:
            added = values["sum"][i], values["count"][i]
            result[key] = (n + rows, total + added[0], count + added[1])
    return result


def shown(role: str, group: tuple[int, float, int]) -> float | None:
    """Total pour ce qui s'additionne ; moyenne ou taux sinon."""
    _, total, count = group
    return total if role == "sum" else total / count if count else None
