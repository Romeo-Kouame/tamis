"""Tableau de bord (F6) : un cube de sommes et d'effectifs, filtrable sans relire les données."""

# ruff: noqa: S608 (seuls des noms internes et des nombres entrent dans le SQL)
from typing import Any

import duckdb

from tamis_engine.analysis import ROWS, Analysis, Dimension, FindingKind, Measure, Role, periods
from tamis_engine.decisions import Conclusion

MAX_DIMENSIONS = 3
MAX_MEASURES = 4
MAX_WITH_COMPUTED = 6  # les colonnes calculées s'ajoutent, sans chasser les autres
MAX_VALUES = 12
MAX_CELLS = 50_000
MAX_POINTS = 400
MAX_SAMPLED = 6  # mesures de l'échantillon et de la matrice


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
    """Ce que la personne a calculé, puis ce que montrent les décisions : chaque preuve est vue."""
    findings = {f.id: f for f in analysis.findings}
    shown = [findings[d.finding] for d in conclusion.decisions]
    measures = [f.measure for f in shown if f.measure is not ROWS]
    dimensions = [f.dimension for f in shown if f.dimension]
    dimensions += [d for f in shown for d in analysis.dimensions if d.column == f.measure.column]
    asked = [m for m in analysis.measures if m.column in analysis.computed]
    wanted = [d for d in analysis.dimensions if d.column in analysis.computed]
    size = min(MAX_MEASURES + len(asked), MAX_WITH_COMPUTED)
    return (
        list(dict.fromkeys(wanted + dimensions + analysis.dimensions))[:MAX_DIMENSIONS],
        list(dict.fromkeys(asked + measures + analysis.measures))[:size],
    )


def _kept(d: Dimension) -> list[str]:
    names = [name for name, _ in d.values]
    return names if len(names) <= MAX_VALUES else names[: MAX_VALUES - 1]


def _key(d: Dimension, kept: list[str], empty: int) -> str:
    """Indice de la valeur. Celui qui suit la dernière valeur désigne les cases vides."""
    whens = " ".join(f"WHEN ? THEN {i}" for i in range(len(kept)))
    return (
        f"CASE WHEN {d.id} IS NULL THEN {empty} ELSE CASE {d.id} {whens} ELSE {len(kept)} END END"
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
        kept = _kept(d)
        grouped = len(d.values) - len(kept)
        values = [{"label": name} for name in kept]
        if grouped:
            values.append({"label": f"Autres ({grouped})"})
        empty = len(values)
        keys.append(_key(d, kept, empty))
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
            {"id": m.id, "label": m.label, "role": m.role.value, "unit": m.unit, "value": m.value}
            for m in measures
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
    return {
        "indicators": [ROWS.id, *ids],
        "charts": charts,
        "matrix": _matrix(analysis),
        "sample": _sample(db, analysis, cube),
    }


def _numbers(analysis: Analysis) -> list[Measure]:
    return [m for m in analysis.measures if m.role is not Role.RATE][:MAX_SAMPLED]


def _matrix(analysis: Analysis) -> dict[str, Any] | None:
    """Tous les liens mesurés, y compris ceux qui ne prouvent rien."""
    shown = {m.id for m in _numbers(analysis)}
    links = [link for link in analysis.links if {link.a.id, link.b.id} <= shown]
    if not links:
        return None
    return {
        "measures": [
            {"id": m.id, "label": m.label}
            for m in _numbers(analysis) if any(m in (link.a, link.b) for link in links)
        ],
        "links": [
            {
                "a": link.a.id, "b": link.b.id, "state": link.state, "rows": link.rows,
                "pearson": round(link.pearson, 3), "spearman": round(link.spearman, 3),
            }
            for link in links
        ],
    }  # fmt: skip


def _sample(
    db: duckdb.DuckDBPyConnection, analysis: Analysis, cube: dict[str, Any]
) -> dict[str, Any] | None:
    """Des lignes tirées au hasard, rangées comme le cube pour suivre les mêmes filtres.

    Seulement des mesures, des catégories et des périodes : ni identifiant, ni texte libre, ni
    donnée personnelle, écartés dès l'analyse.
    """
    measures = _numbers(analysis)
    if not measures:
        return None
    by_id = {d.id: d for d in analysis.dimensions}
    keys, parameters = [], []
    for shown in cube["dimensions"]:
        dimension = by_id[shown["id"]]
        kept = _kept(dimension)
        keys.append(_key(dimension, kept, shown["empty"]))
        parameters += kept
    unit = cube["period"]
    time = f"date_trunc('{unit}', t)::DATE" if unit else "NULL::DATE"
    cells = ", ".join([time, *keys, *(m.id for m in measures)])
    rows = db.execute(
        f"SELECT {cells} FROM work ORDER BY hash(n), n LIMIT {MAX_POINTS}", parameters
    ).fetchall()
    index = {start: i for i, start in enumerate(cube["periods"])}
    width = len(keys)
    return {
        "rows": analysis.rows,
        "measures": [{"id": m.id, "label": m.label, "unit": m.unit} for m in measures],
        "t": [index.get(row[0].isoformat()) if row[0] else None for row in rows],
        "d": [[row[1 + j] for row in rows] for j in range(width)],
        "v": [[row[1 + width + k] for row in rows] for k in range(len(measures))],
    }
