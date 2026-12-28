"""Analyse (F5) : chercher des écarts, des liens et des tendances, puis écarter le hasard.

Tout vient de clean.parquet. Chaque chiffre publié est une Figure, rattachée à son constat ;
chaque constat porte la description du calcul qui l'a produit.
"""

# ruff: noqa: S608 (seuls des noms internes et des nombres entrent dans le SQL)
import datetime as dt
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum
from itertools import combinations
from math import isfinite
from pathlib import Path
from typing import Any

import duckdb

from tamis_engine.cleaning import Cleaned, CorrectionKind, Status
from tamis_engine.columns import Column, ColumnType, plain_name
from tamis_engine.stats import (
    Group,
    Line,
    benjamini_hochberg,
    correlation_p_value,
    line,
    merge,
    surprises,
    welch,
)
from tamis_engine.wording import (
    ADDITIVE,
    AVERAGED,
    OUTCOME,
    number,
    period_name,
    words,
)

MIN_GROUP = 30  # lignes par segment
MIN_PERIODS = 8
MAX_MEASURES = 10
MAX_DIMENSIONS = 8
MAX_SEGMENTS = 50
MAX_OUTCOMES = 6  # valeurs d'une colonne « statut » suivies une par une
SIGNIFICANT = 0.05
NEAR_CERTAIN = 0.001  # exigé pour une confiance élevée
DETERMINED = 0.8  # part de variation au-delà de laquelle un écart est une évidence


class Role(StrEnum):
    SUM = "sum"  # s'additionne : montant, quantité
    MEAN = "mean"  # se moyenne : prix, note, température
    RATE = "rate"  # part de lignes : oui, ou un statut donné


@dataclass(frozen=True)
class Measure:
    id: str
    label: str
    role: Role
    column: int | None  # None : nombre de lignes
    unit: str | None = None
    value: str | None = None  # statut suivi par un taux


@dataclass(frozen=True)
class Dimension:
    id: str
    label: str
    column: int
    values: tuple[tuple[str, int], ...]  # du plus fréquent au plus rare


@dataclass(frozen=True)
class Time:
    column: int
    label: str
    unit: str  # day, week, month ou year


@dataclass(frozen=True)
class Figure:
    id: str
    label: str
    value: float
    text: str


class FindingKind(StrEnum):
    COMPARISON = "comparison"
    CORRELATION = "correlation"
    TREND = "trend"
    ANOMALY = "anomaly"


@dataclass(frozen=True)
class Finding:
    """Un constat et la description complète de son calcul."""

    id: str
    kind: FindingKind
    measure: Measure
    figures: tuple[Figure, ...]
    rows: int
    effect: float  # d de Cohen, ou coefficient de corrélation
    strong: bool  # ampleur au moins moyenne
    p: float | None = None
    q: float | None = None  # p corrigée du nombre de tests
    other: Measure | None = None
    dimension: Dimension | None = None
    segment: str | None = None
    period: tuple[str, str] | None = None
    unchecked: bool = False  # valeurs inhabituelles jamais vérifiées

    def __getitem__(self, id_: str) -> Figure:
        return next(figure for figure in self.figures if figure.id == id_)


@dataclass(frozen=True)
class Skipped:
    subject: str
    reason: str


@dataclass(frozen=True)
class Summary:
    measure: Measure
    count: int
    missing: int
    total: float
    mean: float
    std: float
    minimum: float
    q1: float
    median: float
    q3: float
    maximum: float
    histogram: tuple[tuple[float, float, int], ...]  # de, à, lignes


@dataclass(frozen=True)
class Link:
    """Le lien entre deux mesures, qu'il compte ou non : c'est une case de la matrice."""

    a: Measure
    b: Measure
    pearson: float
    spearman: float
    rows: int
    state: str  # « computed », « same », « linked » (significatif) ou « none »


@dataclass
class Analysis:
    rows: int
    measures: list[Measure] = field(default_factory=list)  # les plus utiles d'abord
    dimensions: list[Dimension] = field(default_factory=list)
    time: Time | None = None
    summaries: list[Summary] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)  # significatifs seulement
    links: list[Link] = field(default_factory=list)
    tests: int = 0
    skipped: list[Skipped] = field(default_factory=list)
    computed: frozenset[int] = frozenset()  # colonnes demandées avec une formule


ROWS = Measure("rows", "Nombre de lignes", Role.SUM, None)


def analyze(
    db: duckdb.DuckDBPyConnection, folder: Path, cleaned: Cleaned, objective: str = ""
) -> Analysis:
    """Crée la table « work » (m… mesures, d… catégories, t date) et l'analyse."""
    result = Analysis(cleaned.rows)
    wanted = words(objective)
    rates = _prepare(db, folder, cleaned, wanted, result)
    unchecked = {
        name
        for entry in cleaned.journal
        if entry.kind is CorrectionKind.OUTLIERS and entry.status is Status.NOT_ANSWERED
        and (name := entry.column)
    }  # fmt: skip
    numbers = [m for m in result.measures if m.role is not Role.RATE]
    result.summaries = [s for m in numbers if (s := _summary(db, m, cleaned.rows))]
    varied = {s.measure.id for s in result.summaries if s.minimum < s.maximum}
    for measure in numbers:
        if measure.id not in varied:
            result.skipped.append(Skipped(measure.label, "Toutes les valeurs sont identiques."))

    tested: list[Finding] = []
    tested += _comparisons(db, cleaned, [*(m for m in numbers if m.id in varied), *rates], result)
    tested += _correlations(db, cleaned, [m for m in numbers if m.id in varied], result)
    trends, anomalies = _trends(db, [ROWS, *result.measures], result)
    tested += trends

    result.tests = len(tested)
    corrected = benjamini_hochberg([finding.p or 0.0 for finding in tested])
    kept = [replace(f, q=q) for f, q in zip(tested, corrected, strict=True) if q < SIGNIFICANT]
    linked = {(f.measure.id, f.other.id) for f in kept if f.other}
    result.links = [
        replace(link, state="linked") if (link.a.id, link.b.id) in linked else link
        for link in result.links
    ]
    names = [column.name for column in cleaned.columns]
    result.findings = [
        replace(
            f,
            unchecked=any(
                m and m.column is not None and names[m.column] in unchecked
                for m in (f.measure, f.other)
            ),
        )
        for f in _best(kept) + anomalies
    ]
    return result


# --- Préparer ---


def _prepare(
    db: duckdb.DuckDBPyConnection,
    folder: Path,
    cleaned: Cleaned,
    wanted: set[str],
    result: Analysis,
) -> list[Measure]:
    """Choisit ce qui se mesure, ce qui se compare et la date. Renvoie les taux par statut."""
    db.execute("CREATE VIEW clean AS FROM read_parquet(?)".replace("?", _path(folder, "clean")))
    db.execute(f"CREATE VIEW after AS FROM read_parquet({_path(folder, 'issues_after')})")

    def relevance(name: str) -> int:
        return -len(wanted & words(name))

    measures: list[Measure] = []
    categories: list[Column] = []
    dates: list[Column] = []
    for column, converted in zip(cleaned.columns, cleaned.converted, strict=True):
        name = column.name
        if column.type is ColumnType.EMPTY:
            result.skipped.append(Skipped(name, "La colonne est vide."))
        elif column.sensitive:
            result.skipped.append(Skipped(name, f"Donnée personnelle ({column.sensitive})."))
        elif column.type in (ColumnType.IDENTIFIER, ColumnType.TEXT):
            result.skipped.append(Skipped(name, "Code ou texte libre : rien à comparer."))
        elif column.type is ColumnType.CATEGORY:
            categories.append(column)
        elif not converted:
            reason = "Restée en texte : une correction proposée n'a pas été acceptée."
            result.skipped.append(Skipped(name, reason))
        elif column.type is ColumnType.DATE:
            dates.append(column)
        elif column.type is ColumnType.BOOLEAN:
            categories.append(column)
            measures.append(Measure(f"m{column.index}", name, Role.RATE, column.index, "%"))
        else:
            plain = plain_name(name)
            averaged = column.unit == "%" or AVERAGED.search(plain)
            additive = bool(ADDITIVE.search(plain)) and not averaged
            if column.additive is not None:  # colonne calculée : choisi avec sa formule
                additive = column.additive
            role = Role.SUM if additive else Role.MEAN
            measures.append(Measure(f"m{column.index}", name, role, column.index, column.unit))

    # Une colonne calculée a été demandée : elle ne laisse jamais sa place. Puis ce que l'objectif
    # nomme, ce qui s'additionne, et l'ordre du fichier.
    result.computed = frozenset(c.index for c in cleaned.columns if c.formula)
    order = list(Role)
    measures.sort(key=lambda m: (
        m.column not in result.computed, relevance(m.label), order.index(m.role), m.column
    ))  # fmt: skip
    for measure in measures[MAX_MEASURES:]:
        result.skipped.append(Skipped(measure.label, f"Au-delà de {MAX_MEASURES} mesures."))
    result.measures = measures[:MAX_MEASURES]

    for column in sorted(categories, key=lambda c: (c.formula is None, relevance(c.name), c.index)):
        boolean = column.type is ColumnType.BOOLEAN
        value = f"CASE WHEN {column.id} THEN 'Oui' ELSE 'Non' END" if boolean else column.id
        values = db.execute(
            f"SELECT {value}, count(*) FROM clean WHERE {column.id} IS NOT NULL"
            f" GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT {MAX_SEGMENTS + 1}"
        ).fetchall()
        if len(values) < 2:
            result.skipped.append(Skipped(column.name, "Une seule valeur : rien à comparer."))
        elif len(values) > MAX_SEGMENTS:
            reason = f"Plus de {MAX_SEGMENTS} valeurs différentes : trop pour comparer."
            result.skipped.append(Skipped(column.name, reason))
        elif len(result.dimensions) == MAX_DIMENSIONS:
            result.skipped.append(Skipped(column.name, f"Au-delà de {MAX_DIMENSIONS} catégories."))
        else:
            result.dimensions.append(
                Dimension(f"d{column.index}", column.name, column.index, tuple(values))
            )

    rates, parameters = [], []
    boolean_columns = {c.index for c in categories if c.type is ColumnType.BOOLEAN}
    cells = [
        f"c{m.column}::INTEGER::DOUBLE AS {m.id}" if m.role is Role.RATE
        else f"c{m.column}::DOUBLE AS {m.id}"
        for m in result.measures
    ]  # fmt: skip
    for d in result.dimensions:
        boolean = d.column in boolean_columns
        source = f"CASE WHEN c{d.column} THEN 'Oui' ELSE 'Non' END" if boolean else f"c{d.column}"
        cells.append(f"CASE WHEN c{d.column} IS NOT NULL THEN {source} END AS {d.id}")
        if OUTCOME.search(plain_name(d.label)) and len(d.values) <= MAX_OUTCOMES and not boolean:
            for i, (text, _) in enumerate(d.values):
                if len(d.values) == 2 and i == 0:
                    continue  # l'un est l'inverse de l'autre : on suit le plus rare
                rate = Measure(f"r{d.column}_{i}", d.label, Role.RATE, d.column, "%", text)
                rates.append(rate)
                cells.append(f"(c{d.column} = ?)::INTEGER::DOUBLE AS {rate.id}")
                parameters.append(text)

    date = min(dates, key=lambda c: (relevance(c.name), -c.filled, c.index), default=None)
    if date:
        odd = f"SELECT n FROM after WHERE kind = 'outlier' AND col = {date.index}"
        cells.append(f"CASE WHEN n NOT IN ({odd}) THEN {date.id}::DATE END AS t")
    else:
        cells.append("NULL::DATE AS t")
    for column in dates:
        if column is not date:
            result.skipped.append(Skipped(column.name, "Une seule date sert aux tendances."))
    db.execute(
        f"CREATE TABLE work AS SELECT n, {', '.join(cells)} FROM clean ORDER BY n", parameters
    )
    if date and (unit := _period_unit(db)):
        result.time = Time(date.index, date.name, unit)
    elif date:
        reason = f"Moins de {MIN_PERIODS} périodes : pas de tendance fiable."
        result.skipped.append(Skipped(date.name, reason))
    return rates


def _path(folder: Path, name: str) -> str:
    return "'" + (folder / f"{name}.parquet").as_posix().replace("'", "''") + "'"


def _period_unit(db: duckdb.DuckDBPyConnection) -> str | None:
    """La plus grande période qui donne assez de points."""
    row = db.execute(
        "SELECT " + ", ".join(
            f"date_diff('{unit}', min(t), max(t)) + 1" for unit in ("year", "month", "week", "day")
        ) + " FROM work"
    ).fetchone()  # fmt: skip
    years, months, weeks, days = (value or 0 for value in row or (0, 0, 0, 0))
    if years >= 2 * MIN_PERIODS:
        return "year"
    for unit, count in (("month", months), ("week", weeks), ("day", days)):
        if count >= MIN_PERIODS:
            return unit
    return None


def _summary(db: duckdb.DuckDBPyConnection, m: Measure, rows: int) -> Summary | None:
    row = db.execute(
        f"SELECT count({m.id}), sum({m.id}), avg({m.id}), stddev_samp({m.id}), min({m.id}),"
        f" quantile_cont({m.id}, 0.25), median({m.id}), quantile_cont({m.id}, 0.75), max({m.id})"
        " FROM work"
    ).fetchone()
    if row is None or not row[0]:
        return None
    count, total, mean, std, low, q1, middle, q3, high = row
    histogram: list[tuple[float, float, int]] = []
    if low < high and isfinite(high - low):
        bins = min(20, max(5, round(count**0.5)))
        width = (high - low) / bins
        counts = dict(
            db.execute(
                f"SELECT least(floor(({m.id} - ?) / ?), ?)::INTEGER, count(*) FROM work"
                f" WHERE {m.id} IS NOT NULL GROUP BY 1",
                [low, width, bins - 1],
            ).fetchall()
        )
        histogram = [
            (low + i * width, low + (i + 1) * width, counts.get(i, 0)) for i in range(bins)
        ]
    return Summary(
        m, count, rows - count, total, mean, std or 0.0, low, q1, middle, q3, high,
        tuple(histogram),
    )  # fmt: skip


# --- Comparer ---


def show(measure: Measure, value: float, *, gap: bool = False) -> str:
    if measure.role is Role.RATE:
        return number(round(100 * value, 1), "" if gap else "%") + (" points" if gap else "")
    return number(round(value) if measure is ROWS else value, measure.unit)


def _comparisons(
    db: duckdb.DuckDBPyConnection, cleaned: Cleaned, measures: list[Measure], result: Analysis
) -> list[Finding]:
    """Chaque segment contre toutes les autres lignes, en valeurs puis en rangs."""
    found: list[Finding] = []
    linked = _linked(db, result.dimensions)
    ranks = "".join(
        f", CASE WHEN {m.id} IS NOT NULL THEN rank() OVER (ORDER BY {m.id})"
        f" + count(*) OVER (PARTITION BY {m.id}) / 2 END AS {_rank(m)}"
        for m in measures
        if m.role is not Role.RATE
    )
    db.execute(f"CREATE TABLE ranked AS SELECT *{ranks} FROM work")
    names = {m.column: m.label for m in measures}
    small: set[str] = set()
    for d in result.dimensions:
        eligible = [
            m for m in measures
            if not _related(cleaned, m.column, d.column) and not _reverse(cleaned, m, d)
        ]  # fmt: skip
        if not eligible:
            continue
        cells = ", ".join(
            f"count({m.id}), avg({m.id}), var_samp({m.id}), avg({_rank(m)}), var_samp({_rank(m)})"
            for m in eligible
        )
        rows = db.execute(
            f"SELECT {d.id}, {cells} FROM ranked WHERE {d.id} IS NOT NULL GROUP BY 1 ORDER BY 1"
        ).fetchall()
        for position, m in enumerate(eligible):
            if m.role is Role.RATE and frozenset((m.column, d.column)) in linked:
                reason = "Les deux colonnes disent la même chose."
                result.skipped.append(Skipped(f"{names[m.column]} selon {d.label}", reason))
                continue
            start = 1 + 5 * position
            groups = {
                row[0]: Group(row[start], row[start + 1], row[start + 2] or 0.0)
                for row in rows
                if row[start]
            }
            if len(groups) < 2:
                continue
            ranked = {
                row[0]: Group(row[start], row[start + 3], row[start + 4] or 0.0)
                for row in rows
                if row[start]
            }
            total = merge(list(groups.values()))
            inside = sum((g.n - 1) * g.var for g in groups.values())
            everything = total.var * (total.n - 1)
            if everything and 1 - inside / everything > DETERMINED:
                reason = "La catégorie détermine presque toute la valeur : ce n'est pas un écart."
                result.skipped.append(Skipped(f"{m.label} selon {d.label}", reason))
                continue
            for segment in list(groups)[: 1 if len(groups) == 2 else None]:
                rest = merge([g for name, g in groups.items() if name != segment])
                if groups[segment].n < MIN_GROUP or rest.n < MIN_GROUP:
                    small.add(d.label)
                elif finding := _compare(m, d, segment, groups[segment], rest):
                    # L'écart doit aussi se voir sur les rangs : quelques très grandes valeurs
                    # ne suffisent pas à le créer.
                    others = merge([g for name, g in ranked.items() if name != segment])
                    second = welch(ranked[segment], others)
                    p = second.p if second and second.value * finding.effect > 0 else 1.0
                    found.append(replace(finding, p=max(finding.p or 0.0, p)))
    db.execute("DROP TABLE ranked")
    for label in sorted(small):
        reason = f"Certaines valeurs ont moins de {MIN_GROUP} lignes : elles ne sont pas comparées."
        result.skipped.append(Skipped(label, reason))
    return found


def _rank(m: Measure) -> str:
    return m.id if m.role is Role.RATE else f"k{m.id}"


def _related(cleaned: Cleaned, a: int | None, b: int | None) -> bool:
    """Une colonne et celle qui en est calculée sont liées d'avance : ce n'est pas un constat."""
    if a is None or b is None:
        return False
    first, second = ({i} | cleaned.columns[i].sources for i in (a, b))
    return bool(first & second)


def _reverse(cleaned: Cleaned, m: Measure, d: Dimension) -> bool:
    """Entre deux taux possibles, on suit le résultat (statut, sinon la dernière colonne)."""
    if m.role is not Role.RATE or m.column is None:
        return False
    both = OUTCOME.search(plain_name(m.label)), OUTCOME.search(plain_name(d.label))
    if bool(both[0]) != bool(both[1]):
        return bool(both[1])
    boolean = cleaned.columns[d.column].type is ColumnType.BOOLEAN
    return (boolean or bool(both[1])) and d.column > m.column


def _linked(db: duckdb.DuckDBPyConnection, dimensions: list[Dimension]) -> set[frozenset[int]]:
    """Catégories dont l'une se déduit de l'autre (ville et région)."""
    linked = set()
    for a, b in combinations(dimensions, 2):
        for x, y in ((a, b), (b, a)):
            row = db.execute(
                f"SELECT sum(best) / sum(total) FROM (SELECT max(k) AS best, sum(k) AS total FROM"
                f" (SELECT {x.id} AS x, count(*) AS k FROM work WHERE {x.id} IS NOT NULL"
                f" AND {y.id} IS NOT NULL GROUP BY {x.id}, {y.id}) GROUP BY x)"
            ).fetchone()
            usual = y.values[0][1] / sum(count for _, count in y.values)
            if row and row[0] and row[0] > 0.98 and usual < 0.9:
                linked.add(frozenset((a.column, b.column)))
    return linked


def _compare(m: Measure, d: Dimension, segment: str, a: Group, b: Group) -> Finding | None:
    gap = welch(a, b)
    if gap is None:
        return None
    figures = [
        Figure("mean", f"Moyenne pour {segment}", a.mean, show(m, a.mean)),
        Figure("rest", "Moyenne des autres lignes", b.mean, show(m, b.mean)),
        Figure("rows", f"Lignes pour {segment}", a.n, number(a.n)),
        Figure("rest_rows", "Autres lignes", b.n, number(b.n)),
        Figure("gap", "Écart", gap.value, show(m, abs(gap.value), gap=True)),
        Figure("low", "Écart, borne basse", gap.low, show(m, gap.low, gap=True)),
        Figure("high", "Écart, borne haute", gap.high, show(m, gap.high, gap=True)),
    ]
    if m.role is not Role.RATE and b.mean > 0 and a.mean >= 0:
        ratio = 100 * gap.value / b.mean
        figures.append(Figure("percent", "Écart relatif", ratio, number(round(abs(ratio)), "%")))
    index = [name for name, _ in d.values].index(segment)
    return Finding(
        f"comparison-{m.id}-{d.id}-{index}", FindingKind.COMPARISON, m, tuple(figures), a.n + b.n,
        gap.effect, abs(gap.effect) >= 0.5, gap.p, dimension=d, segment=segment,
    )  # fmt: skip


# --- Relier ---


def _correlations(
    db: duckdb.DuckDBPyConnection, cleaned: Cleaned, measures: list[Measure], result: Analysis
) -> list[Finding]:
    computed = _computed(db, measures)
    for a, b in combinations(measures, 2):
        if _related(cleaned, a.column, b.column):
            reason = "L'une est calculée à partir de l'autre."
            computed.setdefault(frozenset((a.label, b.label)), reason)
    for reason in dict.fromkeys(computed.values()):
        subject = next(" et ".join(sorted(pair)) for pair, why in computed.items() if why == reason)
        result.skipped.append(Skipped(subject, reason))
    found = []
    for a, b in combinations(sorted(measures, key=lambda m: m.column or 0), 2):
        row = db.execute(
            f"WITH p AS (SELECT {a.id} AS x, {b.id} AS y FROM work"
            f" WHERE {a.id} IS NOT NULL AND {b.id} IS NOT NULL),"
            " r AS (SELECT x, y,"
            " rank() OVER (ORDER BY x) + count(*) OVER (PARTITION BY x) / 2 AS i,"
            " rank() OVER (ORDER BY y) + count(*) OVER (PARTITION BY y) / 2 AS j FROM p)"
            " SELECT count(*), corr(x, y), corr(i, j) FROM r"
        ).fetchone()
        if row is None or row[0] < MIN_GROUP or row[1] is None or row[2] is None:
            continue
        n, pearson, spearman = row
        if not isfinite(pearson) or not isfinite(spearman):
            continue
        if frozenset((a.label, b.label)) in computed:
            result.links.append(Link(a, b, pearson, spearman, n, "computed"))
            continue
        if min(abs(pearson), abs(spearman)) > 0.995:
            reason = "Les deux colonnes disent la même chose."
            result.skipped.append(Skipped(f"{a.label} et {b.label}", reason))
            result.links.append(Link(a, b, pearson, spearman, n, "same"))
            continue
        result.links.append(Link(a, b, pearson, spearman, n, "none"))
        # Les deux mesures doivent s'accorder : une seule valeur extrême ne suffit pas.
        p = max(correlation_p_value(pearson, n), correlation_p_value(spearman, n))
        weakest = min(pearson, spearman, key=abs)
        found.append(
            Finding(
                f"correlation-{a.id}-{b.id}", FindingKind.CORRELATION, a,
                (
                    Figure("pearson", "Corrélation de Pearson", pearson, f"{number(pearson)}"),
                    Figure("spearman", "Corrélation de Spearman", spearman, f"{number(spearman)}"),
                    Figure("rows", "Lignes", n, number(n)),
                ),
                n, weakest, abs(weakest) >= 0.3, p if pearson * spearman > 0 else 1.0, other=b,
            )
        )  # fmt: skip
    return found


def _computed(
    db: duckdb.DuckDBPyConnection, measures: Sequence[Measure]
) -> dict[frozenset[str], str]:
    """Colonnes calculées à partir d'autres (montant = quantité × prix) : lien évident."""
    if len(measures) < 3:
        return {}
    cells = ", ".join(m.id for m in measures)
    rows = db.execute(f"SELECT {cells} FROM work ORDER BY hash(n), n LIMIT 500").fetchall()
    result: dict[frozenset[str], str] = {}
    for (i, a), (j, b) in combinations(enumerate(measures), 2):
        for k, c in enumerate(measures):
            if k in (i, j):
                continue
            full = [
                (r[i], r[j], r[k]) for r in rows
                if r[i] is not None and r[j] is not None and r[k]
            ]  # fmt: skip
            if len(full) < MIN_GROUP:
                continue
            for sign, results in (
                ("×", [x * y for x, y, _ in full]),
                ("+", [x + y for x, y, _ in full]),
            ):
                exact = sum(
                    abs(found - z) <= 0.005 * abs(z)
                    for found, (_, _, z) in zip(results, full, strict=True)
                )
                if exact >= 0.9 * len(full):
                    reason = f"« {c.label} » se calcule : « {a.label} » {sign} « {b.label} »."
                    for pair in ((a, c), (b, c)):
                        result[frozenset(m.label for m in pair)] = reason
    return result


# --- Suivre dans le temps ---


def _trends(
    db: duckdb.DuckDBPyConnection, measures: list[Measure], result: Analysis
) -> tuple[list[Finding], list[Finding]]:
    if result.time is None:
        return [], []
    unit = result.time.unit
    cells = "".join(f", sum({m.id}), count({m.id})" for m in measures if m is not ROWS)
    rows = db.execute(
        f"SELECT date_trunc('{unit}', t)::DATE, min(t), max(t), count(*), count(*){cells}"
        " FROM work WHERE t IS NOT NULL GROUP BY 1 ORDER BY 1"
    ).fetchall()
    starts = list(periods(rows[0][0], rows[-1][0], unit))
    data = {row[0]: row for row in rows}
    # Une première ou une dernière période incomplète créerait une fausse baisse.
    first, last = starts[0], starts[-1]
    end = next_period(last, unit)
    if (rows[0][1] - first).days > 0.1 * (next_period(first, unit) - first).days:
        starts = starts[1:]
    if (end - rows[-1][2]).days - 1 > 0.1 * (end - last).days:
        starts = starts[:-1]
    if len(starts) < MIN_PERIODS:
        reason = f"Moins de {MIN_PERIODS} périodes complètes : pas de tendance fiable."
        result.skipped.append(Skipped(result.time.label, reason))
        return [], []

    if sum(start in data for start in starts) < 0.8 * len(starts):
        reason = "Trop de périodes sans aucune ligne : pas de tendance fiable."
        result.skipped.append(Skipped(result.time.label, reason))
        return [], []

    trends, anomalies = [], []
    for position, m in enumerate(measures):
        at = 3 + 2 * position
        points: list[tuple[int, float]] = []
        used = 0
        for i, start in enumerate(starts):
            row = data.get(start)
            total, count = (row[at] or 0.0, row[at + 1]) if row else (0.0, 0)
            used += count
            if m.role is Role.SUM:
                points.append((i, float(total)))
            elif count >= 5:  # une moyenne sur deux lignes ne dit rien
                points.append((i, total / count))
        fitted = line(points) if len(points) >= MIN_PERIODS else None
        if fitted is None:
            continue
        begin, finish = points[0][0], points[-1][0]
        size = max(abs(fitted.at(begin)), abs(fitted.at(finish)))
        change = fitted.at(finish) - fitted.at(begin)
        names = [period_name(starts[i], unit) for i in (begin, finish)]
        figures = [
            Figure("start", f"Tendance en {names[0]}", fitted.at(begin), show(m, fitted.at(begin))),
            Figure("end", f"Tendance en {names[1]}", fitted.at(finish), show(m, fitted.at(finish))),
            Figure("periods", "Périodes", len(points), number(len(points))),
            Figure("rows", "Lignes", used, number(used)),
        ]
        if m.role is not Role.RATE and fitted.at(begin) > 0 and fitted.at(finish) >= 0:
            ratio = 100 * change / fitted.at(begin)
            figures.append(Figure("percent", "Évolution", ratio, number(round(abs(ratio)), "%")))
        period = starts[begin].isoformat(), starts[finish].isoformat()
        trends.append(
            Finding(
                f"trend-{m.id}", FindingKind.TREND, m, tuple(figures), used, fitted.r,
                abs(fitted.r) >= 0.5 and abs(change) >= 0.1 * size, fitted.p, period=period,
            )
        )  # fmt: skip
        anomalies += _odd_periods(m, points, fitted, starts, unit, used)
    return trends, anomalies


def _odd_periods(
    m: Measure,
    points: list[tuple[int, float]],
    fitted: Line,
    starts: list[dt.date],
    unit: str,
    rows: int,
) -> list[Finding]:
    """Période que les autres ne laissaient pas prévoir, même en tenant compte du hasard."""
    result = []
    for (i, value), p in zip(points, surprises(points, fitted), strict=True):
        usual = fitted.at(i)
        if p < 0.001 and abs(value - usual) > 0.2 * abs(usual):
            start = starts[i].isoformat()
            result.append(
                Finding(
                    f"anomaly-{m.id}-{start}", FindingKind.ANOMALY, m,
                    (
                        Figure("value", period_name(starts[i], unit), value, show(m, value)),
                        Figure("expected", "Attendu selon la tendance", usual, show(m, usual)),
                    ),
                    rows, value - usual, False, p, p, period=(start, start),
                )
            )  # fmt: skip
    return result


def next_period(start: dt.date, unit: str) -> dt.date:
    match unit:
        case "year":
            return start.replace(year=start.year + 1)
        case "month":
            return (start.replace(day=1) + dt.timedelta(32)).replace(day=1)
        case _:
            return start + dt.timedelta(7 if unit == "week" else 1)


def periods(first: dt.date, last: dt.date, unit: str) -> Iterator[dt.date]:
    while first <= last:
        yield first
        first = next_period(first, unit)


def _best(findings: list[Finding]) -> list[Finding]:
    """Un seul segment par mesure et catégorie : le plus marqué. Les écarts minimes sont tus."""
    best: dict[tuple[Any, ...], Finding] = {}
    for f in findings:
        floor = 0.2 if f.kind is FindingKind.COMPARISON else 0.1
        if abs(f.effect) < floor:
            continue
        key: tuple[Any, ...] = (
            f.kind,
            f.measure.id,
            f.other and f.other.id,
            f.dimension and f.dimension.id,
        )
        if f.measure.value is not None:  # un seul statut par catégorie
            key = (f.kind, f.measure.column, None, f.dimension and f.dimension.id)
        if key not in best or abs(f.effect) > abs(best[key].effect):
            best[key] = f
    return list(best.values())
