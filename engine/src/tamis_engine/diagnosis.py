"""Diagnostic (F3) : problèmes, score de qualité et données personnelles.

Le diagnostic ne modifie rien. Il écrit issues.parquet, une ligne par cellule ou ligne concernée,
que l'étape de nettoyage réutilisera.
"""

# ruff: noqa: S608 (seuls des noms c0, c1… et des nombres entrent dans le SQL)
import re
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path

import duckdb

from tamis_engine.columns import Column, ColumnType, TypeChoice, choose, detect
from tamis_engine.database import connect, lock
from tamis_engine.sql import MACROS

EXAMPLES = 5
MAX_COMPARED = 5_000  # écritures différentes dans une colonne
MIN_VALUES_FOR_OUTLIERS = 20
MARKED = "signalée à la vérification"


class IssueKind(StrEnum):
    MISSING = "missing"
    WHITESPACE = "whitespace"
    WRONG_TYPE = "wrong_type"
    DATE_FORMAT = "date_format"
    MIXED_UNIT = "mixed_unit"
    VARIANT = "variant"
    OUTLIER = "outlier"
    DUPLICATE_ROW = "duplicate_row"
    DUPLICATE_ID = "duplicate_id"


@dataclass(frozen=True)
class Example:
    row: int
    value: str | None
    suggestion: str | None


@dataclass(frozen=True)
class Issue:
    kind: IssueKind
    column: int | None  # None : la ligne entière
    count: int
    examples: tuple[Example, ...]


@dataclass(frozen=True)
class Quality:
    """Notes sur 100. Une note arrondie vers le bas : 100 veut dire sans défaut."""

    score: int
    completeness: int
    validity: int
    consistency: int
    uniqueness: int


@dataclass(frozen=True)
class Diagnosis:
    rows: int
    columns: tuple[Column, ...]
    issues: tuple[Issue, ...]
    quality: Quality


def load_tidy(db: duckdb.DuckDBPyConnection, source: Path, width: int) -> None:
    """Crée la table « data » : tout en texte, sans espaces inutiles, marqueurs de vide à NULL."""
    db.execute(MACROS)
    cells = ", ".join(f"tidy(c{i}::VARCHAR) AS c{i}" for i in range(width))
    db.execute(
        f"CREATE TABLE data AS SELECT n, {cells} FROM read_parquet(?) ORDER BY n", [str(source)]
    )


def diagnose(
    folder: Path,
    names: Sequence[str],
    choices: Mapping[int, TypeChoice] | None = None,
    memory_limit: str = "200MB",
    *,
    sensitive: Collection[int] | None = None,
    source: str = "raw.parquet",
    target: str = "issues.parquet",
) -> Diagnosis:
    """Lit folder/raw.parquet et écrit folder/issues.parquet.

    « sensitive » remplace le signalement automatique des colonnes personnelles.
    """
    choices = choices or {}
    with connect(folder / "tmp", memory_limit) as db:
        raw = folder / source
        load_tidy(db, raw, len(names))
        db.execute(
            "CREATE TABLE issues (kind VARCHAR, col INTEGER, n BIGINT, value VARCHAR,"
            " suggestion VARCHAR)"
        )
        for i in range(len(names)):
            _surface(db, i, quoted(raw))
        counted = db.execute("SELECT count(*) FROM data").fetchone()
        rows = counted[0] if counted else 0

        columns = tuple(
            choose(db, detect(db, i, name), choices[i]) if i in choices else detect(db, i, name)
            for i, name in enumerate(names)
        )
        if sensitive is not None:
            columns = tuple(
                replace(c, sensitive=(c.sensitive or MARKED) if c.index in sensitive else None)
                for c in columns
            )
        for column in columns:
            _wrong_type(db, column)
            _outliers(db, column)
            if column.type is ColumnType.DATE:
                _date_formats(db, column)
            if column.type is ColumnType.NUMBER:
                _units(db, column)
            if column.type is ColumnType.CATEGORY:
                _variants(db, column)
            if column.type is ColumnType.IDENTIFIER:
                _repeated_ids(db, column)
        _duplicate_rows(db, len(names))

        db.execute(
            "COPY (SELECT * FROM issues ORDER BY kind, col, n) TO"
            f" '{quoted(folder / target)}' (FORMAT parquet, COMPRESSION zstd)"
        )
        lock(db)
        return Diagnosis(rows, columns, _summary(db), _quality(db, columns, rows))


def quoted(path: Path) -> str:
    return str(path).replace("'", "''")


def _add(db: duckdb.DuckDBPyConnection, kind: IssueKind, column: int | None, query: str) -> None:
    """query renvoie : numéro de ligne, valeur, proposition."""
    db.execute(
        f"INSERT INTO issues SELECT '{kind}', {column if column is not None else 'NULL'}, *"
        f" FROM ({query})"
    )


def _surface(db: duckdb.DuckDBPyConnection, i: int, raw: str) -> None:
    source = f"read_parquet('{raw}')"
    _add(
        db, IssueKind.MISSING, i,
        f"SELECT n, c{i}::VARCHAR, NULL FROM {source}"
        f" WHERE c{i} IS NULL OR is_marker(c{i}::VARCHAR)",
    )  # fmt: skip
    _add(
        db, IssueKind.WHITESPACE, i,
        f"SELECT n, v, squeeze(v) FROM (SELECT n, c{i}::VARCHAR AS v FROM {source})"
        " WHERE v <> squeeze(v) AND NOT is_marker(v)",
    )  # fmt: skip


def _wrong_type(db: duckdb.DuckDBPyConnection, column: Column) -> None:
    if column.type not in (ColumnType.NUMBER, ColumnType.DATE, ColumnType.BOOLEAN):
        return
    _add(
        db, IssueKind.WRONG_TYPE, column.index,
        f"SELECT n, {column.id}, NULL FROM data"
        f" WHERE {column.id} IS NOT NULL AND {column.value_sql} IS NULL",
    )  # fmt: skip


def _date_formats(db: duckdb.DuckDBPyConnection, column: Column) -> None:
    c = column.id
    _add(
        db, IssueKind.DATE_FORMAT, column.index,
        f"""WITH d AS (SELECT n, {c} AS v, date_style({c}) AS s, {column.value_sql} AS day
                       FROM data WHERE {column.value_sql} IS NOT NULL),
                 usual AS (SELECT s FROM d GROUP BY s ORDER BY count(*) DESC, s LIMIT 1)
            SELECT n, v, day::VARCHAR FROM d WHERE s <> (SELECT s FROM usual)""",
    )  # fmt: skip


def _units(db: duckdb.DuckDBPyConnection, column: Column) -> None:
    """Additionner des euros et des francs donnerait un total faux."""
    c = column.id
    _add(
        db, IssueKind.MIXED_UNIT, column.index,
        f"""WITH u AS (SELECT n, {c} AS v, unit({c}) AS u FROM data WHERE unit({c}) <> ''),
                 usual AS (SELECT u FROM u GROUP BY u ORDER BY count(*) DESC, u LIMIT 1)
            SELECT n, v, NULL FROM u WHERE u <> (SELECT u FROM usual)""",
    )  # fmt: skip


def _outliers(db: duckdb.DuckDBPyConnection, column: Column) -> None:
    """Écart interquartile. Pour des montants, très étalés, la règle est appliquée aux ordres
    de grandeur (logarithme) : un prix cent fois trop grand se voit, un gros client non."""
    if column.type not in (ColumnType.NUMBER, ColumnType.DATE):
        return
    value = column.value_sql
    if column.type is ColumnType.DATE:
        value = f"({value} - DATE '1970-01-01')::DOUBLE"
    _add(
        db, IssueKind.OUTLIER, column.index,
        f"""WITH v AS (SELECT n, {column.id} AS v, {value} AS x FROM data),
                 q AS (SELECT count(x) AS filled, avg((x > 0)::INT) AS positive,
                              quantile_cont(x, 0.25) AS q1, quantile_cont(x, 0.75) AS q3,
                              quantile_cont(CASE WHEN x > 0 THEN ln(x) END, 0.25) AS l1,
                              quantile_cont(CASE WHEN x > 0 THEN ln(x) END, 0.75) AS l3 FROM v)
            SELECT n, v, NULL FROM v, q
            WHERE filled >= {MIN_VALUES_FOR_OUTLIERS} AND q3 > q1 AND CASE
              WHEN {str(column.type is ColumnType.DATE).lower()} OR positive < 0.95
                THEN x < q1 - 3 * (q3 - q1) OR x > q3 + 3 * (q3 - q1)
              WHEN x <= 0 THEN x < 0
              ELSE (x > q3 + 3 * (q3 - q1) AND ln(x) > l3 + 1.5 * (l3 - l1))
                   OR ln(x) < l1 - 4.5 * (l3 - l1)
            END""",
    )  # fmt: skip


def _variants(db: duckdb.DuckDBPyConnection, column: Column) -> None:
    """Trois familles : même texte à la casse ou aux accents près, faute de frappe, abréviation."""
    c = column.id
    counts: list[tuple[str, str, int]] = db.execute(f"""
        WITH v AS (SELECT {c} AS v, count(*) AS total FROM data WHERE {c} IS NOT NULL GROUP BY 1)
        SELECT v, trim(regexp_replace(strip_accents(lower(v)), '[^\\p{{L}}\\p{{N}}+#]+', ' ', 'g')),
               total
        FROM v ORDER BY total DESC, v
    """).fetchall()
    spellings: dict[str, list[tuple[str, int]]] = {}
    for value, key, count in counts:
        spellings.setdefault(key or value, []).append((value, count))
    preferred = {key: _best_spelling(options) for key, options in spellings.items()}
    totals = {key: sum(count for _, count in options) for key, options in spellings.items()}
    # Comparer chaque écriture à toutes les autres n'a de sens que pour une vraie catégorie.
    merged = _similar(db, totals, preferred) if len(totals) <= MAX_COMPARED else {}

    changes = []
    for value, key, _ in counts:
        key = key or value
        target = preferred[merged.get(key, key)]
        if value != target:
            changes.append((value, target))
    if not changes:
        return
    db.execute("CREATE OR REPLACE TABLE changes (value VARCHAR, target VARCHAR)")
    db.executemany("INSERT INTO changes VALUES (?, ?)", changes)
    _add(
        db, IssueKind.VARIANT, column.index,
        f"SELECT n, value, target FROM data JOIN changes ON {c} = value",
    )  # fmt: skip


def _best_spelling(options: list[tuple[str, int]]) -> str:
    """La plus fréquente, sauf si une écriture mieux formée (majuscule, accents) est courante."""

    def care(value: str) -> int:
        accents = any(ord(letter) > 127 for letter in value)
        return 2 * (value[:1].isupper() and not value.isupper()) + accents

    common = [value for value, count in options if count * 5 >= options[0][1]]
    return max(common, key=care)  # à égalité, max garde la première, donc la plus fréquente


def _similar(
    db: duckdb.DuckDBPyConnection, totals: dict[str, int], preferred: dict[str, str]
) -> dict[str, str]:
    """Rapproche une écriture rare d'une écriture fréquente. Ce n'est qu'une proposition."""
    db.execute("CREATE OR REPLACE TABLE keys (k VARCHAR, total BIGINT)")
    db.executemany("INSERT INTO keys VALUES (?, ?)", list(totals.items()))
    pairs = db.execute("""
        SELECT rare.k, usual.k FROM keys rare JOIN keys usual
          ON usual.total >= 5 AND rare.total <= greatest(1, usual.total / 10)
         AND abs(length(rare.k) - length(usual.k)) <= 2 AND length(usual.k) >= 4
        WHERE rare.k <> usual.k
          AND damerau_levenshtein(rare.k, usual.k) <= if(length(usual.k) >= 9, 2, 1)
          AND regexp_replace(rare.k, '\\D', '', 'g') = regexp_replace(usual.k, '\\D', '', 'g')
        ORDER BY damerau_levenshtein(rare.k, usual.k) DESC, usual.total, usual.k DESC
    """).fetchall()
    merged: dict[str, str] = dict(pairs)  # la dernière paire, la plus proche, l'emporte
    for key in totals:
        if key not in merged and re.fullmatch(r"[A-Z]{2,4}", preferred[key]):
            longer = [k for k in totals if totals[k] > totals[key] and _abbreviates(key, k)]
            if len(longer) == 1:
                merged[key] = longer[0]
    return {k: v for k, v in merged.items() if v not in merged}


def _abbreviates(short: str, long: str) -> bool:
    """« abj » abrège « abidjan » : même initiale, lettres dans le même ordre."""
    letters = iter(long)
    return len(long) > len(short) + 1 and short[0] == long[0] and all(s in letters for s in short)


def _repeated_ids(db: duckdb.DuckDBPyConnection, column: Column) -> None:
    """Un identifiant presque toujours unique ne devrait pas se répéter."""
    if column.distinct < 0.9 * column.filled or column.distinct == column.filled:
        return
    c = column.id
    _add(
        db, IssueKind.DUPLICATE_ID, column.index,
        f"SELECT n, {c}, NULL FROM data WHERE {c} IS NOT NULL"
        f" QUALIFY row_number() OVER (PARTITION BY {c} ORDER BY n) > 1",
    )  # fmt: skip


def _duplicate_rows(db: duckdb.DuckDBPyConnection, width: int) -> None:
    """La première ligne est gardée ; la proposition contient son numéro."""
    cells = ", ".join(f"c{i}" for i in range(width))
    _add(
        db, IssueKind.DUPLICATE_ROW, None,
        f"""SELECT n, NULL, first_n::VARCHAR FROM
            (SELECT n, min(n) OVER (PARTITION BY md5_number(row({cells})::VARCHAR)) AS first_n
             FROM data) WHERE n > first_n""",
    )  # fmt: skip
    # Une ligne répétée répète aussi son identifiant : un seul signalement suffit.
    db.execute(
        f"DELETE FROM issues WHERE kind = '{IssueKind.DUPLICATE_ID}'"
        f" AND n IN (SELECT n FROM issues WHERE kind = '{IssueKind.DUPLICATE_ROW}')"
    )


def _summary(db: duckdb.DuckDBPyConnection) -> tuple[Issue, ...]:
    groups = db.execute(f"""
        SELECT kind, col, count(*),
               list({{'n': n, 'v': value, 's': suggestion}} ORDER BY n)[:{EXAMPLES}]
        FROM issues GROUP BY kind, col
    """).fetchall()
    order = list(IssueKind)
    issues = [
        Issue(
            IssueKind(kind),
            column,
            count,
            tuple(Example(e["n"], e["v"], e["s"]) for e in examples),
        )
        for kind, column, count, examples in groups
    ]
    return tuple(sorted(issues, key=lambda i: (order.index(i.kind), i.column or 0)))


def _quality(db: duckdb.DuckDBPyConnection, columns: Iterable[Column], rows: int) -> Quality:
    columns = tuple(columns)
    totals: dict[str, int] = dict(
        db.execute("SELECT kind, count(*) FROM issues GROUP BY kind").fetchall()
    )
    filled = sum(c.filled for c in columns)
    typed = [c for c in columns if c.type is not ColumnType.EMPTY]
    categories = [c for c in typed if c.type is ColumnType.CATEGORY]
    clean = targets = 0
    for column in categories:
        row = db.execute(
            f"SELECT count(DISTINCT value), count(DISTINCT suggestion) FROM issues"
            f" WHERE kind = '{IssueKind.VARIANT}' AND col = {column.index}"
        ).fetchone()
        variants, touched = row or (0, 0)
        real = column.distinct - variants  # catégories une fois les variantes réunies
        targets += real
        clean += real - touched
    completeness = filled / max(1, rows * len(columns))
    validity = 1 - totals.get(IssueKind.WRONG_TYPE, 0) / max(1, filled)
    consistency = clean / targets if targets else 1.0
    uniqueness = 1 - totals.get(IssueKind.DUPLICATE_ROW, 0) / max(1, rows)
    score = 40 * completeness + 30 * validity + 15 * consistency + 15 * uniqueness

    def floor(value: float) -> int:
        return int(value + 1e-9)

    return Quality(
        score=floor(score),
        completeness=floor(100 * completeness),
        validity=floor(100 * validity),
        consistency=floor(100 * consistency),
        uniqueness=floor(100 * uniqueness),
    )
