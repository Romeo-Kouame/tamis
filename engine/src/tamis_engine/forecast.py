"""Prévisions : la suite probable de chaque mesure, avec une marge d'erreur mesurée.

Rien de savant : trois façons de prolonger une courbe, que l'on peut refaire à la main. Chacune est
essayée sur le passé du fichier, en cachant à chaque fois ce qui a suivi. La meilleure est gardée,
et sa marge vient de ses propres erreurs. Une série trop courte ou trop irrégulière n'est pas
prévue : la raison est donnée à la place.
"""

import datetime as dt
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from math import isfinite, sqrt
from typing import Any

import duckdb

from tamis_engine.analysis import ROWS, Analysis, Role, next_period
from tamis_engine.insight import described, period_series, shown_measures, whole_periods
from tamis_engine.stats import t_quantile

LEVEL = 0.8  # la vraie valeur tombe dans la fourchette environ huit fois sur dix
MIN_TESTS = 5  # essais sur le passé, sans quoi la marge ne serait pas mesurée
MAX_TESTS = 60
MAX_SHOWN = 120  # périodes passées renvoyées au site


@dataclass(frozen=True)
class Rhythm:
    """Ce qu'il faut de passé, et jusqu'où prévoir, selon la période."""

    needed: int
    ahead: int
    recent: int  # périodes qui donnent le niveau actuel
    season: int | None  # longueur d'un cycle


RHYTHMS = {
    "day": Rhythm(42, 14, 14, 7),
    "week": Rhythm(16, 4, 4, None),
    "month": Rhythm(12, 3, 3, 12),
    "year": Rhythm(10, 2, 2, None),
}

type Method = Callable[[Sequence[float], int], list[float]]


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def _level(recent: int) -> Method:
    """La moyenne des dernières périodes, répétée."""
    return lambda past, ahead: [_mean(past[-recent:])] * ahead


def _slope(recent: int) -> Method:
    """Le mouvement des douze dernières périodes, prolongé de moins en moins fort."""

    def method(past: Sequence[float], ahead: int) -> list[float]:
        kept = past[-max(12, 2 * recent) :]
        middle, level = (len(kept) - 1) / 2, _mean(kept)
        spread = sum((i - middle) ** 2 for i in range(len(kept)))
        slope = sum((i - middle) * (value - level) for i, value in enumerate(kept)) / spread
        end = level + slope * middle
        steps, reached = [], 0.0
        for h in range(1, ahead + 1):
            reached += 0.9**h
            steps.append(end + slope * reached)
        return steps

    return method


def _season(length: int, recent: int) -> Method:
    """Le même moment du cycle précédent, corrigé de ce qui a changé depuis."""

    def method(past: Sequence[float], ahead: int) -> list[float]:
        if length == 7:  # quatre semaines donnent un jour type plus sûr qu'une seule
            return [_mean(past[len(past) - 28 + h % 7 :: 7]) for h in range(ahead)]
        before = past[len(past) - length - recent : len(past) - length]
        change = _mean(past[-recent:]) - _mean(before)
        return [past[len(past) - length + h % length] + change for h in range(ahead)]

    return method


def _methods(rhythm: Rhythm, size: int) -> dict[str, tuple[int, Method]]:
    """Chaque façon de prévoir, avec le passé qu'il lui faut."""
    shortest = max(2 * rhythm.recent, 6)
    found = {
        "level": (shortest, _level(rhythm.recent)),
        "trend": (shortest, _slope(rhythm.recent)),
    }
    if rhythm.season:
        needed = 28 if rhythm.season == 7 else rhythm.season + rhythm.recent
        if size >= needed + MIN_TESTS:
            found["season"] = (needed, _season(rhythm.season, rhythm.recent))
    return found


@dataclass(frozen=True)
class Forecast:
    method: str
    values: tuple[float, ...]
    margins: tuple[float, ...]
    tests: int
    error: float  # erreur moyenne sur la période suivante, constatée sur le passé


def forecast(values: Sequence[float], rhythm: Rhythm) -> Forecast | str:
    """La prévision, ou la raison de ne pas en donner : « short », « flat » ou « erratic »."""
    size = len(values)
    if size < rhythm.needed:
        return "short"
    if not all(map(isfinite, values)) or max(values) == min(values):
        return "flat"
    methods = _methods(rhythm, size)
    # Toutes les façons sont jugées sur les mêmes périodes cachées.
    first = max(max(needed for needed, _ in methods.values()), size - MAX_TESTS)
    best: tuple[float, str, list[list[float]]] | None = None
    for name, (_, method) in methods.items():
        errors: list[list[float]] = [[] for _ in range(rhythm.ahead)]
        for origin in range(first, size):
            for h, guess in enumerate(method(values[:origin], min(rhythm.ahead, size - origin))):
                errors[h].append(values[origin + h] - guess)
        score = _mean([abs(e) for column in errors for e in column])
        if best is None or score < best[0] * 0.98:  # à égalité, la plus simple
            best = (score, name, errors)
    assert best is not None  # noqa: S101
    _, name, errors = best
    if len(errors[0]) < MIN_TESTS:
        return "short"
    guesses = methods[name][1](values, rhythm.ahead)
    margins: list[float] = []
    for column in errors:
        margin = margins[-1] if margins else 0.0  # plus loin n'est jamais plus sûr
        if len(column) >= 3:
            usual = sqrt(sum(e * e for e in column) / len(column))
            margin = max(margin, t_quantile(len(column) - 1, LEVEL) * usual)
        margins.append(margin)
    if margins[0] > abs(guesses[0]):
        return "erratic"
    return Forecast(
        name, tuple(guesses), tuple(margins), len(errors[0]), _mean([abs(e) for e in errors[0]])
    )


def add_forecasts(db: duckdb.DuckDBPyConnection, analysis: Analysis, cube: dict[str, Any]) -> None:
    """Complète le cube : une prévision par mesure du tableau de bord, sur tout le fichier."""
    if analysis.time is None:
        cube["forecast"] = None
        return
    unit, rhythm = analysis.time.unit, RHYTHMS[analysis.time.unit]
    first, last = db.execute("SELECT min(t), max(t) FROM work").fetchall()[0]
    starts = whole_periods(db, unit, first, last)
    if not starts:
        cube["forecast"] = None
        return
    measures = [ROWS, *shown_measures(analysis, cube)]
    table = period_series(db, unit, starts, measures, None).get(None)
    ahead: list[dt.date] = []
    for _ in range(rhythm.ahead):
        ahead.append(next_period((ahead or starts)[-1], unit))
    described_: list[dict[str, Any]] = []
    for position, m in enumerate(measures):
        series = table[position] if table else [None] * len(starts)
        filled = [value for value in series if value is not None]
        found = forecast(filled, rhythm) if len(filled) == len(series) else "gaps"
        entry = {**described(m), "series": series[-MAX_SHOWN:]}
        if isinstance(found, str):
            entry["reason"] = found
        else:
            low = 0.0 if m.role is Role.RATE or min(filled) >= 0 else float("-inf")
            high = 1.0 if m.role is Role.RATE else float("inf")
            entry |= {
                "method": found.method,
                "tests": found.tests,
                "error": found.error,
                "points": [
                    [min(max(edge, low), high) for edge in (value, value - gap, value + gap)]
                    for value, gap in zip(found.values, found.margins, strict=True)
                ],
            }
        described_.append(entry)
    cube["forecast"] = {
        "unit": unit,
        "starts": [start.isoformat() for start in starts[-MAX_SHOWN:]],
        "ahead": [start.isoformat() for start in ahead],
        # La période suivante a déjà commencé dans le fichier : la prévision vaut pour elle entière.
        "started": last >= ahead[0],
        "needed": rhythm.needed,
        "periods": len(starts),
        "measures": described_,
    }
