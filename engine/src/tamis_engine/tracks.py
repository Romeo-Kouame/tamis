"""De quoi suivre une décision dans les fichiers suivants. Lu par followup.py."""

# ruff: noqa: S608 (seuls des noms internes entrent dans le SQL)
import datetime as dt
from typing import Any

import duckdb

from tamis_engine.analysis import MAX_OUTCOMES, Analysis, Measure, Role
from tamis_engine.columns import plain_name
from tamis_engine.wording import OUTCOME

MAX_CELLS = 12_000


def build_tracks(db: duckdb.DuckDBPyConnection, analysis: Analysis) -> dict[str, Any]:
    """Effectif, moyenne et variance de chaque mesure, par catégorie et par période.

    Le tableau de bord ne garde que quatre mesures et aucune variance : il ne suffirait pas.
    """
    first, last = db.execute("SELECT min(t), max(t) FROM work").fetchall()[0]
    unit = _unit(first, last, sum(len(d.values) for d in analysis.dimensions))
    time = f"date_trunc('{unit}', t)::DATE" if unit else "NULL::DATE"
    measures: list[tuple[Measure, str]] = [(m, m.id) for m in analysis.measures]
    # Toutes les valeurs d'un statut : d'un fichier à l'autre, la plus rare peut changer.
    parameters = []
    for d in analysis.dimensions:
        if OUTCOME.search(plain_name(d.label)) and 2 <= len(d.values) <= MAX_OUTCOMES:
            for i, (text, _) in enumerate(d.values):
                rate = Measure(f"r{d.column}_{i}", d.label, Role.RATE, d.column, "%", text)
                measures.append((rate, f"({d.id} = ?)::INTEGER::DOUBLE"))
                parameters.append(text)
    cells = "".join(f", count({x}), avg({x}), var_samp({x})" for _, x in measures)
    repeated = [p for p in parameters for _ in range(3)]
    dimensions = []
    for d in analysis.dimensions:
        names = [name for name, _ in d.values]
        rows = db.execute(
            f"SELECT {time}, {d.id}{cells} FROM work WHERE {d.id} IS NOT NULL"
            " GROUP BY 1, 2 ORDER BY 1, 2",
            repeated,
        ).fetchall()
        dimensions.append(
            {
                "id": d.id,
                "label": d.label,
                "values": names,
                "cells": [
                    [row[0] and row[0].isoformat(), names.index(row[1]), list(row[2:])]
                    for row in rows
                ],
            }
        )
    return {
        "version": 1,
        "start": first and first.isoformat(),
        "end": last and last.isoformat(),
        "measures": [
            {"id": m.id, "label": m.label, "role": m.role.value, "unit": m.unit, "value": m.value}
            for m, _ in measures
        ],
        "dimensions": dimensions,
    }


def _unit(first: dt.date | None, last: dt.date | None, values: int) -> str | None:
    """La période la plus fine possible : la date de la décision coupe le fichier plus juste."""
    if first is None or last is None:
        return None
    days = (last - first).days + 1
    for unit, size in (("day", 1), ("month", 30)):
        if days / size * values <= MAX_CELLS and (unit != "day" or days <= 100):
            return unit
    return "year"
