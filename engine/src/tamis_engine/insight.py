"""Comprendre le fichier : ce qui pèse le plus, les jours forts, les ruptures.

Tout part de la table « work » de l'analyse. Aucune ligne du fichier n'en sort, seulement des
totaux. Ce que le site calcule lui-même à partir du cube (cascade, carte) n'est pas ici.
"""

# ruff: noqa: S608 (seuls des noms c0, m0… et des nombres entrent dans le SQL)
import datetime as dt
import re
from dataclasses import dataclass, replace
from math import isfinite
from pathlib import Path
from typing import Any

import duckdb

from tamis_engine.analysis import (
    ROWS,
    Analysis,
    Dimension,
    Measure,
    Role,
    next_period,
    periods,
)
from tamis_engine.cleaning import Cleaned
from tamis_engine.columns import Column, ColumnType, plain_name
from tamis_engine.diagnosis import quoted
from tamis_engine.stats import benjamini_hochberg, shift

MAX_SHARES = 6  # colonnes
MAX_TOP = 40  # valeurs nommées par colonne
MIN_REPEATS = 3  # lignes par valeur : un numéro de facture, toujours différent, ne pèse rien
MAX_LABEL = 60
MAX_DAYS = 1_100  # trois ans, un carré par jour
MIN_DAYS = 14
MIN_POINTS = 16  # périodes pour chercher une rupture
MIN_ROWS = 60
MAX_BREAKS = 8
CERTAIN = 0.01
# « Heure de vente », pas « Heures d'absence », qui est une durée.
HOUR_NAME = re.compile(r"^heure\b|\bhoraires?\b|^hour\b|^time\b")


def described(m: Measure) -> dict[str, Any]:
    return {"id": m.id, "label": m.label, "role": m.role.value, "unit": m.unit, "value": m.value}


def shown_measures(analysis: Analysis, cube: dict[str, Any]) -> list[Measure]:
    """Les mesures du tableau de bord, dans le même ordre."""
    known = {m.id: m for m in analysis.measures}
    return [
        known.get(m["id"])
        or Measure(m["id"], m["label"], Role(m["role"]), None, m["unit"], m["value"])
        for m in cube["measures"]
    ]


def add_insights(
    db: duckdb.DuckDBPyConnection,
    folder: Path,
    cleaned: Cleaned,
    analysis: Analysis,
    cube: dict[str, Any],
) -> None:
    """Complète le cube. « db » doit avoir la vue « clean » et la table « work »."""
    _add_hours(db, folder, cleaned, analysis)
    measures = shown_measures(analysis, cube)
    cube["shares"] = _shares(db, cleaned, analysis, measures)
    cube["days"] = _days(db, analysis, measures)
    cube["hours"] = _hours(db, measures)
    cube["breaks"] = _breaks(db, analysis, cube)
    cube["rows"] = _write_rows(db, folder, cleaned)


# --- Ce qui pèse le plus (80/20) ---


def _shares(
    db: duckdb.DuckDBPyConnection, cleaned: Cleaned, analysis: Analysis, measures: list[Measure]
) -> list[dict[str, Any]]:
    """Part de chaque valeur dans le total, y compris pour les colonnes trop riches pour les
    graphiques : une liste de trois cents produits est justement celle qu'il faut trier."""
    additive = [ROWS, *(m for m in measures if m.role is Role.SUM)]
    compared = {d.column for d in analysis.dimensions}
    order = [d.column for d in analysis.dimensions]
    order += [c.index for c in cleaned.columns if c.index not in compared]
    result: list[dict[str, Any]] = []
    for column in (cleaned.columns[i] for i in order):
        repeated = column.distinct >= 3 and column.filled >= MIN_REPEATS * column.distinct
        named = column.type in (ColumnType.CATEGORY, ColumnType.IDENTIFIER, ColumnType.TEXT)
        if column.sensitive or not named or not repeated:
            continue
        if part := _share(db, column, additive, column.index not in compared):
            result.append(part)
        if len(result) == MAX_SHARES:
            break
    return result


def _share(
    db: duckdb.DuckDBPyConnection, column: Column, measures: list[Measure], wide: bool
) -> dict[str, Any] | None:
    cells = ", ".join(
        "count(*)::DOUBLE" if m is ROWS else f"coalesce(sum({m.id}), 0)" for m in measures
    )
    rows = db.execute(
        f"SELECT {column.id}, {cells} FROM clean JOIN work USING (n)"
        f" WHERE {column.id} IS NOT NULL GROUP BY 1 ORDER BY 1"
    ).fetchall()
    if len(rows) < 3 or max(len(row[0]) for row in rows) > MAX_LABEL:
        return None  # des phrases, pas des noms
    parts = []
    for position, m in enumerate(measures, 1):
        kept = sorted(
            ((row[0], row[position]) for row in rows if row[position] > 0),
            key=lambda pair: (-pair[1], pair[0]),
        )
        total = sum(value for _, value in kept)
        if len(kept) < 3 or not isfinite(total):
            continue
        needed, reached = 0, 0.0
        while reached < 0.8 * total * (1 - 1e-9):
            reached += kept[needed][1]
            needed += 1
        parts.append(
            {
                "id": m.id, "total": total, "count": len(kept), "needed": needed,
                "reached": reached / total, "negative": sum(row[position] < 0 for row in rows),
                "top": [[name, value] for name, value in kept[:MAX_TOP]],
            }
        )  # fmt: skip
    if not parts:
        return None
    return {
        "id": f"d{column.index}", "label": column.name, "count": len(rows), "wide": wide,
        "measures": parts,
    }  # fmt: skip


# --- Jours et heures ---


def _add_hours(
    db: duckdb.DuckDBPyConnection, folder: Path, cleaned: Cleaned, analysis: Analysis
) -> None:
    """Table « hours » (n, h). Le nettoyage ne garde que le jour d'une date : l'heure se relit dans
    le fichier reçu, à côté de la date ou dans une colonne « Heure »."""
    db.execute("CREATE TEMP TABLE hours (n BIGINT, h INTEGER)")
    if analysis.time is None:
        return
    candidates = [analysis.time.column]
    candidates += [
        c.index for c in cleaned.columns
        if c.index != analysis.time.column and not c.sensitive and c.type is not ColumnType.EMPTY
        and c.formula is None and HOUR_NAME.search(plain_name(c.name))
    ]  # fmt: skip
    raw = folder / "raw.parquet"
    if not raw.exists():  # un tableau déjà propre, sans import
        return
    for i in candidates:
        # « 14:30 » après une date ; « 14:30 », « 14h30 » ou « 14 » dans une colonne d'heures.
        pattern = r"[ T](\d{1,2}):\d{2}" if i == candidates[0] else r"^\s*(\d{1,2})(?:$|\s?[:hH.])"
        db.execute(
            "INSERT INTO hours SELECT n, h FROM (SELECT n,"
            f" try_cast(regexp_extract(c{i}::VARCHAR, '{pattern}', 1) AS INTEGER) AS h"
            " FROM read_parquet(?) SEMI JOIN work USING (n)) WHERE h BETWEEN 0 AND 23",
            [str(raw)],
        )
        count, distinct = db.execute("SELECT count(*), count(DISTINCT h) FROM hours").fetchall()[0]
        if count >= 0.8 * analysis.rows and distinct >= 3:
            break
        db.execute("DELETE FROM hours")


def _totals(measures: list[Measure]) -> str:
    return "".join(f", coalesce(sum({m.id}), 0), count({m.id})" for m in measures)


def _days(
    db: duckdb.DuckDBPyConnection, analysis: Analysis, measures: list[Measure]
) -> dict[str, Any] | None:
    """Un total par jour du calendrier, jours sans ligne compris."""
    if analysis.time is None:
        return None
    first, last = db.execute("SELECT min(t), max(t) FROM work").fetchall()[0]
    if (last - first).days + 1 < MIN_DAYS:
        return None
    start = max(first, last - dt.timedelta(MAX_DAYS - 1))
    rows = db.execute(
        f"SELECT date_diff('day', ?, t), count(*){_totals(measures)} FROM work WHERE t >= ?"
        " GROUP BY 1 ORDER BY 1",
        [start, start],
    ).fetchall()
    size = (last - start).days + 1
    table: list[list[float]] = [[0] * size for _ in range(1 + 2 * len(measures))]
    for day, *values in rows:
        for column, value in zip(table, values, strict=True):
            column[day] = value
    return {
        "label": analysis.time.label,
        "start": start.isoformat(),
        "cut": start > first,
        "n": table[0],
        "m": [
            {"sum": table[1 + 2 * k], "count": table[2 + 2 * k]} for k in range(len(measures))
        ],
    }  # fmt: skip


def _hours(db: duckdb.DuckDBPyConnection, measures: list[Measure]) -> list[list[float]] | None:
    """Une ligne par case remplie : jour de la semaine (0 pour lundi), heure, lignes, puis somme
    et effectif de chaque mesure."""
    rows = db.execute(
        f"SELECT isodow(t) - 1, h, count(*){_totals(measures)} FROM work JOIN hours USING (n)"
        " WHERE t IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2"
    ).fetchall()
    return [list(row) for row in rows] or None


# --- Ruptures ---


@dataclass(frozen=True)
class _Break:
    measure: Measure
    dimension: Dimension | None
    value: str | None
    series: list[float | None]
    at: int
    before: float
    after: float
    p: float


def _breaks(
    db: duckdb.DuckDBPyConnection, analysis: Analysis, cube: dict[str, Any]
) -> dict[str, Any] | None:
    """Le moment où un niveau change et reste changé. Une progression régulière n'en est pas une."""
    if analysis.time is None:
        return None
    first, last = db.execute("SELECT min(t), max(t) FROM work").fetchall()[0]
    for unit, days in (("month", 30.4), ("week", 7), ("day", 1)):
        if (last - first).days / days < MIN_POINTS:
            continue
        starts = whole_periods(db, unit, first, last)
        if len(starts) >= MIN_POINTS:
            break
    else:
        return None
    measures = [ROWS, *analysis.measures]
    everywhere = period_series(db, unit, starts, measures, None)
    if sum(value or 0 for value in everywhere[None][0]) < MIN_ROWS:
        return None
    wanted: list[tuple[Measure, Dimension | None, str | None, list[float | None]]] = [
        (m, None, None, values) for m, values in zip(measures, everywhere[None], strict=True)
    ]
    # Une valeur peut chuter sans que le total bouge : la mesure principale est suivie pour chacune.
    main = next((m for m in measures[1:] if m.role is Role.SUM), ROWS)
    shown = {d["id"] for d in cube["dimensions"]}
    for d in analysis.dimensions:
        if d.id not in shown:
            continue
        frequent = {name for name, count in d.values[:12] if count >= MIN_ROWS}
        for name, series in sorted(period_series(db, unit, starts, [main], d).items(), key=str):
            if name in frequent:
                wanted.append((main, d, name, series[0]))

    found, tests = [], 0
    for m, dimension, name, values in wanted:
        points = [(i, value) for i, value in enumerate(values) if value is not None]
        if len(points) < MIN_POINTS:
            continue
        tests += 1
        change = shift([value for _, value in points])
        if change is None:
            continue
        gap = abs(change.after - change.before)
        floor = 0.05 if m.role is Role.RATE else 0.15 * max(abs(change.before), abs(change.after))
        if gap >= floor:
            found.append(
                _Break(
                    m, dimension, name, values, points[change.at][0], change.before,
                    change.after, change.p,
                )
            )  # fmt: skip
    # Les séries sans rupture comptent dans la correction : plus on cherche, plus on exige.
    corrected = benjamini_hochberg([b.p for b in found] + [1.0] * (tests - len(found)))
    kept = sorted(
        (replace(b, p=q) for b, q in zip(found, corrected, strict=False) if q < CERTAIN),
        key=lambda b: (b.dimension is not None, b.p),
    )
    return {
        "unit": unit,
        "starts": [start.isoformat() for start in starts],
        "tests": tests,
        "main": {"measure": described(main), "series": everywhere[None][measures.index(main)]},
        "found": [
            {
                "measure": described(b.measure),
                "dimension": b.dimension and {"id": b.dimension.id, "label": b.dimension.label},
                "value": b.value, "series": b.series, "at": b.at,
                "before": b.before, "after": b.after,
                "percent": 100 * (b.after / b.before - 1)
                if b.measure.role is not Role.RATE and b.before > 0 and b.after >= 0 else None,
            }
            for b in kept[:MAX_BREAKS]
        ],
    }  # fmt: skip


def whole_periods(
    db: duckdb.DuckDBPyConnection, unit: str, first: dt.date, last: dt.date
) -> list[dt.date]:
    """Les périodes entières : la première et la dernière, à moitié vides, feraient une chute."""
    begin = db.execute(f"SELECT date_trunc('{unit}', ?::DATE)::DATE", [first]).fetchall()[0][0]
    starts = list(periods(begin, last, unit))
    if first > begin:
        starts = starts[1:]
    if starts and next_period(starts[-1], unit) - dt.timedelta(1) > last:
        starts = starts[:-1]
    return starts


def period_series(
    db: duckdb.DuckDBPyConnection,
    unit: str,
    starts: list[dt.date],
    measures: list[Measure],
    dimension: Dimension | None,
) -> dict[str | None, list[list[float | None]]]:
    """Une valeur par période : total de ce qui s'additionne, moyenne ou part du reste."""
    key = dimension.id if dimension else "NULL"
    cells = "".join(
        ", count(*)::DOUBLE, count(*)" if m is ROWS else f", sum({m.id}), count({m.id})"
        for m in measures
    )
    rows = db.execute(
        f"SELECT {key}, date_trunc('{unit}', t)::DATE{cells} FROM work WHERE t IS NOT NULL"
        + (f" AND {key} IS NOT NULL" if dimension else "")
        + " GROUP BY 1, 2"
    ).fetchall()
    places = {start: i for i, start in enumerate(starts)}
    empty: list[float | None] = [0.0 if m.role is Role.SUM else None for m in measures]
    result: dict[str | None, list[list[float | None]]] = {}
    for name, start, *values in rows:
        if start not in places:
            continue
        table = result.setdefault(name, [[blank] * len(starts) for blank in empty])
        for k, m in enumerate(measures):
            total, count = values[2 * k], values[2 * k + 1]
            if m.role is Role.SUM:
                table[k][places[start]] = float(total or 0.0)
            elif count >= 5:  # une moyenne sur deux lignes ne dit rien
                table[k][places[start]] = total / count
    return result


# --- Les lignes derrière chaque chiffre ---


def _write_rows(db: duckdb.DuckDBPyConnection, folder: Path, cleaned: Cleaned) -> dict[str, Any]:
    """rows.parquet : les lignes propres, sans les colonnes personnelles, avec le jour et l'heure
    qui ont servi aux calculs. Lu par rows.py."""
    kept = [
        (c, ok) for c, ok in zip(cleaned.columns, cleaned.converted, strict=True)
        if not c.sensitive and c.type is not ColumnType.EMPTY
    ]  # fmt: skip
    cells = "".join(f", clean.{c.id}" for c, _ in kept)
    db.execute(
        f"COPY (SELECT clean.n, work.t, hours.h{cells} FROM clean JOIN work USING (n)"
        " LEFT JOIN hours USING (n) ORDER BY clean.n)"
        f" TO '{quoted(folder / 'rows.parquet')}' (FORMAT parquet, COMPRESSION zstd)"
    )
    return {
        "columns": [
            {
                "id": c.id, "name": c.name, "unit": c.unit,
                "type": c.type.value if ok or c.type not in _CONVERTED else "text",
            }
            for c, ok in kept
        ],
        "hidden": [c.name for c in cleaned.columns if c.sensitive],
    }  # fmt: skip


_CONVERTED = (ColumnType.NUMBER, ColumnType.DATE, ColumnType.BOOLEAN)
