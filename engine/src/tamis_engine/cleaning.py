"""Nettoyage validé (F4) : proposer, puis appliquer seulement ce qui est permis.

- Sans risque : appliqué d'office, l'information reste la même.
- À risque : appliqué seulement si l'utilisateur l'a accepté.
Ce qui est accepté est exactement ce qui a été montré : les lignes, les valeurs de remplacement
et les nombres sont fixés au moment de la proposition.
"""

# ruff: noqa: S608 (seuls des noms c0, c1… et des nombres entrent dans le SQL)
import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from enum import StrEnum
from pathlib import Path

import duckdb

from tamis_engine.columns import Column, ColumnType, TypeChoice
from tamis_engine.database import connect
from tamis_engine.diagnosis import (
    Diagnosis,
    Example,
    IssueKind,
    Quality,
    diagnose,
    load_tidy,
    quoted,
)
from tamis_engine.wording import number as written

MAX_GROUPS = 10  # au-delà, les fusions d'une colonne forment une seule question
MAX_FILL_SHARE = 0.4  # au-delà, remplir reviendrait à inventer la colonne
MIN_MOST_FREQUENT = 0.5  # en dessous, la valeur la plus fréquente est un choix arbitraire


class CorrectionKind(StrEnum):
    # Sans risque
    TRIM = "trim"
    MARKERS = "markers"
    CONVERT = "convert"
    # À risque
    DUPLICATES = "duplicates"
    AMBIGUOUS = "ambiguous"
    INVALID = "invalid"
    UNITS = "units"
    MERGE = "merge"
    OUTLIERS = "outliers"
    FILL = "fill"


SAFE = {CorrectionKind.TRIM, CorrectionKind.MARKERS, CorrectionKind.CONVERT}
# Refuser l'une d'elles laisse la colonne en texte : la convertir perdrait des valeurs.
BLOCKS_CONVERSION = {CorrectionKind.AMBIGUOUS, CorrectionKind.INVALID, CorrectionKind.UNITS}
CONVERTED = {ColumnType.NUMBER, ColumnType.DATE, ColumnType.BOOLEAN}


class Method(StrEnum):
    MEDIAN = "median"
    MEAN = "mean"
    MOST_FREQUENT = "most_frequent"
    CLEAR = "clear"
    REMOVE_ROW = "remove_row"
    DAY_FIRST = "day_first"
    MONTH_FIRST = "month_first"
    DECIMAL_COMMA = "decimal_comma"
    DECIMAL_POINT = "decimal_point"


@dataclass(frozen=True)
class Option:
    method: Method
    label: str
    value: str | None = None  # valeur de remplacement, fixée dès la proposition


@dataclass(frozen=True)
class Correction:
    id: str
    kind: CorrectionKind
    column: int | None
    title: str
    reason: str
    count: int
    examples: tuple[Example, ...]
    options: tuple[Option, ...] = ()  # la première est conseillée
    target: str | None = None  # écriture retenue pour une fusion ; None : toute la colonne

    @property
    def safe(self) -> bool:
        return self.kind in SAFE


@dataclass(frozen=True)
class Decision:
    accept: bool
    method: Method | None = None


class InvalidDecisions(ValueError):
    """Réponse manquante, inconnue ou avec une méthode non proposée."""


class Status(StrEnum):
    APPLIED = "applied"
    REFUSED = "refused"
    NOT_ANSWERED = "not_answered"  # mode automatique


@dataclass(frozen=True)
class JournalEntry:
    id: str
    kind: CorrectionKind
    column: str | None
    title: str
    reason: str
    status: Status
    method: Method | None
    count: int  # cellules ou lignes réellement changées


@dataclass(frozen=True)
class Cleaned:
    rows: int
    columns: tuple[Column, ...]
    converted: tuple[bool, ...]  # faux : la colonne est restée en texte
    journal: tuple[JournalEntry, ...]
    quality_before: Quality
    quality_after: Quality


def count_of(n: int, one: str, many: str | None = None) -> str:
    """« 1 ligne », « 1 248 lignes »."""
    return f"{n:,}".replace(",", "\u00a0") + f" {one if n < 2 else many or one + 's'}"


# --- Proposer ---


def propose(folder: Path, diagnosis: Diagnosis, memory_limit: str = "200MB") -> list[Correction]:
    """À partir du diagnostic : d'abord les corrections sans risque, puis les questions."""
    found = {(issue.kind, issue.column): issue for issue in diagnosis.issues}
    result: list[Correction] = []
    with connect(folder / "tmp", memory_limit) as db:
        load_tidy(db, folder / "raw.parquet", len(diagnosis.columns))
        db.execute("CREATE TABLE issues AS FROM read_parquet(?)", [str(folder / "issues.parquet")])
        if issue := found.get((IssueKind.DUPLICATE_ROW, None)):
            result.append(
                Correction(
                    "duplicates", CorrectionKind.DUPLICATES, None,
                    f"Supprimer {count_of(issue.count, 'doublon exact', 'doublons exacts')}",
                    "Ces lignes sont identiques à une autre. Deux opérations identiques peuvent"
                    " être réelles : vérifiez avant d'accepter.",
                    issue.count, issue.examples,
                )
            )  # fmt: skip
        for column in diagnosis.columns:
            result += _surface(db, column, found)
            result += _reading(db, column, found)
            result += _merges(db, column, found)
            result += _outliers(column, found)
            result += _fill(db, column, found, diagnosis.rows)
    order = list(CorrectionKind)
    return sorted(result, key=lambda c: order.index(c.kind))


type Found = Mapping[tuple[IssueKind, int | None], object]


def _issue_examples(
    db: duckdb.DuckDBPyConnection, where: str, parameters: list[object] | None = None
) -> tuple[int, tuple[Example, ...]]:
    rows = db.execute(
        f"SELECT n, value, suggestion, count(*) OVER () FROM issues WHERE {where}"
        " ORDER BY n LIMIT 5",
        parameters or [],
    ).fetchall()
    return (rows[0][3] if rows else 0), tuple(Example(*row[:3]) for row in rows)


def _surface(db: duckdb.DuckDBPyConnection, column: Column, found: Found) -> list[Correction]:
    i, result = column.index, []
    if (IssueKind.WHITESPACE, i) in found:
        count, examples = _issue_examples(db, f"kind = 'whitespace' AND col = {i}")
        result.append(
            Correction(
                f"trim-{i}", CorrectionKind.TRIM, i,
                f"Retirer les espaces inutiles dans « {column.name} »",
                "Un espace invisible suffit à séparer deux valeurs identiques.",
                count, examples,
            )
        )  # fmt: skip
    count, examples = _issue_examples(db, f"kind = 'missing' AND col = {i} AND value IS NOT NULL")
    if count:
        result.append(
            Correction(
                f"markers-{i}", CorrectionKind.MARKERS, i,
                f"Unifier les valeurs vides de « {column.name} »",
                "« N/A », « - » ou « ? » deviennent de vraies cases vides.",
                count, examples,
            )
        )  # fmt: skip
    return result


def _reading(db: duckdb.DuckDBPyConnection, column: Column, found: Found) -> list[Correction]:
    """Conversion : sans risque si toutes les valeurs se lisent d'une seule façon."""
    if column.type not in CONVERTED:
        return []
    i, result = column.index, []
    kind = {
        ColumnType.NUMBER: "nombre",
        ColumnType.DATE: "date",
        ColumnType.BOOLEAN: "oui ou non",
    }[column.type]
    if column.ambiguous:
        rows = db.execute(
            f"SELECT n, {column.id}, ({column.value_sql})::VARCHAR FROM data"
            f" WHERE {column.id} IS NOT NULL ORDER BY n LIMIT 5"
        ).fetchall()
        if column.type is ColumnType.DATE:
            options = [
                Option(Method.DAY_FIRST, "Jour, puis mois"),
                Option(Method.MONTH_FIRST, "Mois, puis jour"),
            ]
            first, title = column.month_first, f"Choisir l'ordre des dates de « {column.name} »"
            reason = "« 03/04/2025 » peut être le 3 avril ou le 4 mars. Le fichier ne permet pas"
            reason += " de trancher."
        else:
            options = [
                Option(Method.DECIMAL_COMMA, "La virgule sépare les décimales"),
                Option(Method.DECIMAL_POINT, "Le point sépare les décimales"),
            ]
            first, title = column.decimal == ".", f"Choisir la lecture de « {column.name} »"
            reason = "« 1.234 » peut valoir mille deux cent trente-quatre ou un virgule deux."
            reason += " Le fichier ne permet pas de trancher."
        result.append(
            Correction(
                f"ambiguous-{i}", CorrectionKind.AMBIGUOUS, i, title, reason, column.filled,
                tuple(Example(*row) for row in rows), tuple(options[::-1] if first else options),
            )
        )  # fmt: skip
    if (IssueKind.WRONG_TYPE, i) in found:
        count, examples = _issue_examples(db, f"kind = 'wrong_type' AND col = {i}")
        result.append(
            Correction(
                f"invalid-{i}", CorrectionKind.INVALID, i,
                f"Vider {count_of(count, 'valeur illisible', 'valeurs illisibles')} dans"
                f" « {column.name} »",
                f"La colonne contient des valeurs de type {kind}, sauf celles-ci. Si vous refusez,"
                " elle reste en texte.",
                count, examples, (Option(Method.CLEAR, "Vider ces cases"),),
            )
        )  # fmt: skip
    if (IssueKind.MIXED_UNIT, i) in found:
        count, examples = _issue_examples(db, f"kind = 'mixed_unit' AND col = {i}")
        result.append(
            Correction(
                f"units-{i}", CorrectionKind.UNITS, i,
                f"Vider {count_of(count, 'montant', 'montants')} dans une autre unité",
                f"La colonne « {column.name} » est en {(column.unit or '').upper()}, sauf ces"
                " cases. Les additionner donnerait un total faux. Si vous refusez, elle reste"
                " en texte.",
                count, examples, (Option(Method.CLEAR, "Vider ces cases"),),
            )
        )  # fmt: skip
    if not result:
        count, examples = _issue_examples(db, f"kind = 'date_format' AND col = {i}")
        detail = (
            f" {count_of(count, 'date écrite', 'dates écrites')} autrement passent au même format."
            if count
            else ""
        )
        result.append(
            Correction(
                f"convert-{i}", CorrectionKind.CONVERT, i,
                f"Lire « {column.name} » comme {kind}",
                f"Toutes les valeurs se lisent d'une seule façon.{detail}",
                column.filled, examples,
            )
        )  # fmt: skip
    return result


def _merges(db: duckdb.DuckDBPyConnection, column: Column, found: Found) -> list[Correction]:
    i = column.index
    if (IssueKind.VARIANT, i) not in found:
        return []
    groups = db.execute(
        "SELECT suggestion, count(DISTINCT value), count(*) FROM issues"
        f" WHERE kind = 'variant' AND col = {i} GROUP BY 1 ORDER BY 3 DESC, 1"
    ).fetchall()
    reason = (
        "Ces écritures se ressemblent à la casse, aux accents, à une faute de frappe ou à une"
        " abréviation près. Vérifiez qu'elles désignent bien la même chose."
    )
    if len(groups) > MAX_GROUPS:
        count, examples = _issue_examples(db, f"kind = 'variant' AND col = {i}")
        title = f"Réunir les écritures proches de « {column.name} »"
        return [Correction(f"merge-{i}", CorrectionKind.MERGE, i, title, reason, count, examples)]
    result = []
    for number, (target, spellings, count) in enumerate(groups, 1):
        examples = tuple(
            Example(*row)
            for row in db.execute(
                "SELECT min(n), value, suggestion FROM issues WHERE kind = 'variant'"
                f" AND col = {i} AND suggestion = ? GROUP BY 2, 3"
                " ORDER BY count(*) DESC, 2 LIMIT 5",
                [target],
            ).fetchall()
        )
        title = f"Remplacer {count_of(spellings, 'écriture')} par « {target} »"
        if column.sensitive:  # ce titre figure dans le rapport, fait pour être transmis
            title = f"Réunir {count_of(spellings + 1, 'écriture')} proches dans « {column.name} »"
        result.append(
            Correction(
                f"merge-{i}-{number}", CorrectionKind.MERGE, i, title, reason, count, examples,
                target=target,
            )
        )  # fmt: skip
    return result


def _outliers(column: Column, found: Found) -> list[Correction]:
    issue = found.get((IssueKind.OUTLIER, column.index))
    if issue is None:
        return []
    count, examples = issue.count, issue.examples  # type: ignore[attr-defined]
    return [
        Correction(
            f"outliers-{column.index}", CorrectionKind.OUTLIERS, column.index,
            f"Écarter {count_of(count, 'valeur inhabituelle', 'valeurs inhabituelles')} de"
            f" « {column.name} »",
            "Ces valeurs sont très loin des autres. Elles peuvent être des erreurs de saisie ou"
            " des cas réels.",
            count, examples,
            (
                Option(Method.CLEAR, "Vider ces cases"),
                Option(Method.REMOVE_ROW, "Supprimer ces lignes"),
            ),
        )
    ]  # fmt: skip


def _fill(
    db: duckdb.DuckDBPyConnection, column: Column, found: Found, rows: int
) -> list[Correction]:
    """Remplissage calculé sur les valeurs saines : ni doublons, ni valeurs inhabituelles."""
    i, missing = column.index, rows - column.filled
    if (
        not missing
        or missing > MAX_FILL_SHARE * rows
        or column.ambiguous
        or column.sensitive
        or column.type not in (ColumnType.NUMBER, ColumnType.CATEGORY, ColumnType.BOOLEAN)
    ):
        return []
    sound = (
        f"data WHERE {column.id} IS NOT NULL AND n NOT IN (SELECT n FROM issues WHERE"
        f" kind = 'duplicate_row' OR (col = {i} AND kind IN ('outlier', 'mixed_unit', 'variant')))"
    )
    options: tuple[Option, ...]
    if column.type is ColumnType.NUMBER:
        row = db.execute(
            f"SELECT median(x), avg(x) FROM (SELECT {column.value_sql} AS x FROM {sound})"
        )
        median, mean = row.fetchall()[0]
        if median is None:
            return []
        texts = [_number_text(value, column.decimal) for value in (median, mean)]
        options = (
            Option(Method.MEDIAN, f"Valeur médiane : {written(median)}", texts[0]),
            Option(Method.MEAN, f"Moyenne : {written(mean)}", texts[1]),
        )
    else:
        best = db.execute(
            f"SELECT {column.id}, count(*) / sum(count(*)) OVER () FROM {sound}"
            " GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1"
        ).fetchone()
        if best is None or best[1] < MIN_MOST_FREQUENT:
            return []
        options = (Option(Method.MOST_FREQUENT, f"Valeur la plus fréquente : {best[0]}", best[0]),)
    _, examples = _issue_examples(db, f"kind = 'missing' AND col = {i}")
    return [
        Correction(
            f"fill-{i}", CorrectionKind.FILL, i,
            f"Remplir {count_of(missing, 'case vide', 'cases vides')} dans « {column.name} »",
            "La vraie valeur est inconnue : remplir facilite les calculs, mais peut fausser les"
            " comparaisons.",
            missing, tuple(replace(e, suggestion=options[0].value) for e in examples), options,
        )
    ]  # fmt: skip


def _number_text(value: float, decimal: str | None) -> str:
    """Écrit comme dans la colonne, pour être relu de la même façon."""
    text = f"{value:.2f}".rstrip("0").rstrip(".") if abs(value) >= 1 else f"{value:.4g}"
    return text.replace(".", decimal or ".")


# --- Appliquer ---


def clean(
    folder: Path,
    diagnosis: Diagnosis,
    corrections: list[Correction],
    decisions: Mapping[str, Decision] | None,
    memory_limit: str = "200MB",
) -> Cleaned:
    """Écrit clean.parquet, changes.parquet et journal.json. L'original n'est jamais touché.

    decisions=None : mode automatique, seules les corrections sans risque sont appliquées.
    """
    methods = _check(corrections, decisions)
    names = [column.name for column in diagnosis.columns]
    journal: list[JournalEntry] = []
    with connect(folder / "tmp", memory_limit) as db:
        load_tidy(db, folder / "raw.parquet", len(names))
        issues = quoted(folder / "issues.parquet")
        db.execute(f"CREATE VIEW issues AS FROM read_parquet('{issues}')")
        db.execute(
            "CREATE TABLE changes (correction VARCHAR, n BIGINT, col INTEGER, before VARCHAR,"
            " after VARCHAR)"
        )
        columns = list(diagnosis.columns)
        blocked = set()
        for correction in corrections:
            i, accepted = correction.column, correction.id in methods
            method = methods.get(correction.id)
            if accepted and correction.kind is CorrectionKind.AMBIGUOUS and i is not None:
                columns[i] = _interpret(columns[i], method)
            if not accepted and correction.kind in BLOCKS_CONVERSION:
                blocked.add(i)
        # Une ligne retirée ne doit plus changer : les suppressions passent en premier.
        steps = sorted(
            corrections,
            key=lambda c: (
                c.kind is not CorrectionKind.DUPLICATES
                and methods.get(c.id) is not Method.REMOVE_ROW
            ),
        )
        applied: dict[str, int] = {}
        for correction in steps:
            if correction.id in methods:
                applied[correction.id] = _apply(db, correction, methods[correction.id])
        converted = tuple(
            c.type in CONVERTED and c.index not in blocked and _all_readable(db, c) for c in columns
        )
        for correction in corrections:
            status = (
                Status.APPLIED if correction.id in methods
                else Status.NOT_ANSWERED if decisions is None
                else Status.REFUSED
            )  # fmt: skip
            journal.append(
                JournalEntry(
                    correction.id,
                    correction.kind,
                    None if correction.column is None else names[correction.column],
                    correction.title,
                    correction.reason,
                    status,
                    methods.get(correction.id),
                    applied.get(correction.id, 0),
                )
            )
        cells = ", ".join(
            f"{_final(db, c) if ok else c.id} AS {c.id}"
            for c, ok in zip(columns, converted, strict=True)
        )
        _copy(db, f"SELECT n, {cells} FROM data ORDER BY n", folder / "clean.parquet")
        _copy(db, "SELECT * FROM changes ORDER BY n, col, correction", folder / "changes.parquet")
        counted = db.execute("SELECT count(*) FROM data").fetchone()

    after = diagnose(
        folder,
        names,
        {
            c.index: TypeChoice(c.type, "." if ok else c.decimal, False if ok else c.month_first)
            for c, ok in zip(columns, converted, strict=True)
            if c.type is not ColumnType.EMPTY
        },
        memory_limit,
        source="clean.parquet",
        target="issues_after.parquet",
    )
    result = Cleaned(
        rows=counted[0] if counted else 0,
        columns=tuple(columns),
        converted=converted,
        journal=tuple(journal),
        quality_before=diagnosis.quality,
        quality_after=after.quality,
    )
    content = json.dumps([asdict(entry) for entry in journal], ensure_ascii=False, indent=2)
    (folder / "journal.json").write_text(content + "\n", encoding="utf-8", newline="\n")
    return result


def _check(
    corrections: list[Correction], decisions: Mapping[str, Decision] | None
) -> dict[str, Method | None]:
    """Méthode de chaque correction à appliquer. Refuse toute réponse incomplète ou inconnue."""
    methods: dict[str, Method | None] = {c.id: None for c in corrections if c.safe}
    if decisions is None:
        return methods
    questions = {c.id: c for c in corrections if not c.safe}
    if unknown := decisions.keys() - questions.keys():
        raise InvalidDecisions(f"Corrections inconnues : {', '.join(sorted(unknown))}")
    if absent := questions.keys() - decisions.keys():
        raise InvalidDecisions(f"Corrections sans réponse : {', '.join(sorted(absent))}")
    for id_, decision in decisions.items():
        if not decision.accept:
            continue
        options = [option.method for option in questions[id_].options]
        method = decision.method or (options[0] if options else None)
        if method is not None and method not in options:
            raise InvalidDecisions(f"Méthode non proposée pour {id_} : {method}")
        methods[id_] = method
    return methods


def _interpret(column: Column, method: Method | None) -> Column:
    column = replace(column, ambiguous=False)
    if column.type is ColumnType.DATE:
        return replace(column, month_first=method is Method.MONTH_FIRST)
    return replace(column, decimal="," if method is Method.DECIMAL_COMMA else ".")


def _apply(
    db: duckdb.DuckDBPyConnection,
    correction: Correction,
    method: Method | None,
) -> int:
    """Note chaque changement dans « changes », puis modifie « data ». Renvoie le nombre."""
    id_, i = correction.id, correction.column
    here = f"FROM issues WHERE col = {i} AND kind ="
    match correction.kind:
        case CorrectionKind.DUPLICATES:
            return _remove(db, id_, "SELECT n FROM issues WHERE kind = 'duplicate_row'")
        case CorrectionKind.OUTLIERS if method is Method.REMOVE_ROW:
            return _remove(db, id_, f"SELECT n {here} 'outlier'")
        case CorrectionKind.TRIM:  # déjà fait à la lecture : il reste à le noter
            return _note(db, id_, i, f"SELECT n, value, suggestion {here} 'whitespace'")
        case CorrectionKind.MARKERS:
            return _note(
                db, id_, i, f"SELECT n, value, NULL {here} 'missing' AND value IS NOT NULL"
            )
        case CorrectionKind.CONVERT:
            _note(db, id_, i, f"SELECT n, value, suggestion {here} 'date_format'")
            return _number(db, f"SELECT count(c{i}) FROM data")
        case CorrectionKind.AMBIGUOUS:
            return _number(db, f"SELECT count(c{i}) FROM data")
        case CorrectionKind.INVALID:
            return _update(db, id_, i, f"SELECT n, value, NULL {here} 'wrong_type'")
        case CorrectionKind.UNITS:
            return _update(db, id_, i, f"SELECT n, value, NULL {here} 'mixed_unit'")
        case CorrectionKind.OUTLIERS:
            return _update(db, id_, i, f"SELECT n, value, NULL {here} 'outlier'")
        case CorrectionKind.MERGE:
            only = f" AND suggestion = '{correction.target.replace(chr(39), chr(39) * 2)}'" if (
                correction.target is not None
            ) else ""  # fmt: skip
            return _update(db, id_, i, f"SELECT n, value, suggestion {here} 'variant'{only}")
        case CorrectionKind.FILL:
            value = next(option.value for option in correction.options if option.method is method)
            text = (value or "").replace("'", "''")
            return _update(db, id_, i, f"SELECT n, NULL, '{text}' {here} 'missing'", empty=True)


def _number(db: duckdb.DuckDBPyConnection, query: str) -> int:
    row = db.execute(query).fetchone()
    return int(row[0]) if row else 0


def _note(db: duckdb.DuckDBPyConnection, id_: str, i: int | None, query: str) -> int:
    """query renvoie : ligne, avant, après. Les lignes déjà retirées sont ignorées."""
    return _number(
        db,
        f"INSERT INTO changes SELECT '{id_}', q.n, {i}, q.* EXCLUDE (n) FROM ({query}) q"
        " WHERE q.n IN (SELECT n FROM data)",
    )


def _update(
    db: duckdb.DuckDBPyConnection, id_: str, i: int | None, query: str, *, empty: bool = False
) -> int:
    """Ne touche que les cases encore remplies, ou encore vides pour un remplissage."""
    state = "IS NULL" if empty else "IS NOT NULL"
    db.execute(
        f"CREATE OR REPLACE TEMP TABLE step AS SELECT q.* FROM ({query}) q(n, before, after)"
        f" JOIN data USING (n) WHERE data.c{i} {state}"
    )
    count = _number(db, f"INSERT INTO changes SELECT '{id_}', n, {i}, before, after FROM step")
    db.execute(f"UPDATE data SET c{i} = step.after FROM step WHERE data.n = step.n")
    return count


def _remove(db: duckdb.DuckDBPyConnection, id_: str, query: str) -> int:
    db.execute(
        f"INSERT INTO changes SELECT '{id_}', n, NULL, 'ligne', NULL FROM data WHERE n IN ({query})"
    )
    return _number(db, f"DELETE FROM data WHERE n IN ({query})")


def _all_readable(db: duckdb.DuckDBPyConnection, column: Column) -> bool:
    query = (
        f"SELECT count(*) FROM data WHERE {column.id} IS NOT NULL AND {column.value_sql} IS NULL"
    )
    return _number(db, query) == 0


def _final(db: duckdb.DuckDBPyConnection, column: Column) -> str:
    """Expression typée. L'heure et les décimales ne sont retirées que si elles sont absentes."""
    value = column.value_sql
    if column.type is ColumnType.DATE:
        if _number(db, f"SELECT count(read_clock({column.id})) FROM data"):
            return f"({value} + coalesce(read_clock({column.id}), TIME '00:00:00'))::TIMESTAMP"
    elif column.type is ColumnType.NUMBER and not _number(
        db, f"SELECT count(*) FROM data WHERE {value} <> trunc({value}) OR abs({value}) > 1e15"
    ):
        return f"({value})::BIGINT"
    return value


def _copy(db: duckdb.DuckDBPyConnection, query: str, target: Path) -> None:
    db.execute(f"COPY ({query}) TO '{quoted(target)}' (FORMAT parquet, COMPRESSION zstd)")
