"""Colonnes calculées : une formule écrite comme dans un tableur, sur les données déjà nettoyées.

La formule n'est jamais exécutée telle quelle. Elle est lue mot à mot, et chaque morceau reconnu
est traduit : seuls des noms c0, c1…, des nombres et des textes protégés entrent dans le SQL.
"""

# ruff: noqa: S608 (voir ci-dessus)
import re
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from math import isfinite
from pathlib import Path

import duckdb

from tamis_engine.cleaning import Cleaned
from tamis_engine.columns import Column, ColumnType, plain_name
from tamis_engine.database import connect
from tamis_engine.diagnosis import quoted
from tamis_engine.wording import ADDITIVE, AVERAGED, MONTHS

MAX_LENGTH = 300
MAX_DEPTH = 30
MAX_SQL = 20_000
MAX_COMPUTED = 5
MAX_NAME = 60
WEEKDAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
WORD = re.compile(r"[^\W\d_]+")
KINDS = {
    ColumnType.NUMBER: "number",
    ColumnType.DATE: "date",
    ColumnType.BOOLEAN: "flag",
}
NAMES = {
    "number": "un nombre", "date": "une date", "flag": "un oui ou non", "text": "un texte",
    "year": "un nombre",
}  # fmt: skip


class FormulaError(ValueError):
    """Une formule refusée, avec la raison à montrer et la place du problème."""

    def __init__(self, message: str, at: int = 0) -> None:
        super().__init__(message)
        self.message = message
        self.at = at


@dataclass(frozen=True)
class Computed:
    name: str
    formula: str
    total: bool | None = None  # s'additionne ; None : deviné


@dataclass(frozen=True)
class Compiled:
    sql: str
    kind: str  # number, year, date, flag ou text
    unit: str | None = None
    additive: bool = False
    constant: bool = True
    sources: frozenset[int] = frozenset()


def _key(text: str) -> str:
    """Majuscules et accents ne comptent pas. La longueur reste la même : les places aussi."""
    return "".join(
        next((c for c in unicodedata.normalize("NFD", letter) if not unicodedata.combining(c)),
             letter).lower()[:1] or letter
        for letter in text
    )  # fmt: skip


def _literal(text: str) -> str:
    return "'" + text.replace("\0", "").replace("'", "''") + "'"


class _Reader:
    """Lecture de gauche à droite. Du moins au plus prioritaire : ou, et, comparer, +, ×, −x."""

    def __init__(self, text: str, columns: Sequence[Column], kinds: Sequence[str]) -> None:
        self.text = text
        self.plain = _key(text)
        self.at = 0
        self.depth = 0
        self.columns = columns
        self.kinds = kinds
        # Le nom le plus long d'abord : « Prix de vente » avant « Prix ».
        self.names = sorted(
            ((_key(c.name), i) for i, c in enumerate(columns)), key=lambda pair: -len(pair[0])
        )

    # --- Avancer dans le texte ---

    def skip(self) -> None:
        while self.at < len(self.text) and self.text[self.at].isspace():
            self.at += 1

    def sign(self, *signs: str) -> str | None:
        self.skip()
        for sign in signs:
            if self.text.startswith(sign, self.at):
                self.at += len(sign)
                return sign
        return None

    def word(self, *words: str) -> str | None:
        self.skip()
        found = WORD.match(self.plain, self.at)
        if found and found[0] in words:
            self.at = found.end()
            return found[0]
        return None

    def expect(self, sign: str, message: str) -> None:
        if self.sign(sign) is None:
            raise FormulaError(message, self.at)

    # --- Lire ---

    def read(self) -> Compiled:
        found = self.either()
        self.skip()
        if self.at < len(self.text):
            rest = self.text[self.at : self.at + 20]
            raise FormulaError(f"Je ne comprends pas « {rest} ».", self.at)
        return found

    def either(self) -> Compiled:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise FormulaError("Cette formule a trop de parenthèses.", self.at)
        left = self.both()
        while (at := self.at, self.word("ou"))[1]:
            left = self.logic("OR", left, self.both(), at)
        self.depth -= 1
        return left

    def both(self) -> Compiled:
        left = self.compare()
        while (at := self.at, self.word("et"))[1]:
            left = self.logic("AND", left, self.compare(), at)
        return left

    def logic(self, operator: str, a: Compiled, b: Compiled, at: int) -> Compiled:
        for side in (a, b):
            self.need(side, "flag", at)
        return _joined(f"({a.sql} {operator} {b.sql})", "flag", a, b)

    def compare(self) -> Compiled:
        left, at = self.plus(), self.at
        sign = self.sign("<=", ">=", "<>", "≤", "≥", "≠", "<", ">", "=")
        if sign is None:
            return left
        right = self.plus()
        sign = {"≤": "<=", "≥": ">=", "≠": "<>"}.get(sign, sign)
        numbers = {"number", "year"}
        if left.kind != right.kind and not {left.kind, right.kind} <= numbers:
            raise FormulaError(
                f"On ne peut pas comparer {NAMES[left.kind]} avec {NAMES[right.kind]}.", at
            )
        a, b = left.sql, right.sql
        if left.kind == "text":  # « abidjan » et « Abidjan » désignent la même ville
            a, b = (f"lower(strip_accents({side}))" for side in (a, b))
        return _joined(f"({a} {sign} {b})", "flag", left, right)

    def plus(self) -> Compiled:
        left = self.times()
        while (at := self.at, sign := self.sign("+", "-", "−"))[1]:
            right = self.times()
            if left.kind == right.kind == "date":
                raise FormulaError("Entre deux dates, écrivez jours([fin] ; [début]).", at)
            for side in (left, right):
                self.need(side, "number", at)
            units = {side.unit for side in (left, right) if not side.constant}
            left = replace(
                _joined(f"({left.sql} {'+' if sign == '+' else '-'} {right.sql})", "number",
                        left, right),
                unit=units.pop() if len(units) == 1 else None,
                additive=all(side.additive for side in (left, right) if not side.constant)
                and not (left.constant or right.constant),
            )  # fmt: skip
        return left

    def times(self) -> Compiled:
        left = self.negative()
        while (at := self.at, sign := self.sign("*", "×", "/", "÷"))[1]:
            right = self.negative()
            for side in (left, right):
                self.need(side, "number", at)
            divided = sign in ("/", "÷")
            sql = f"({left.sql} / nullif({right.sql}, 0))" if divided else (
                f"({left.sql} * {right.sql})"
            )  # fmt: skip
            units = {side.unit for side in (left, right) if side.unit and side.unit != "%"}
            same = divided and not right.constant
            left = replace(
                _joined(sql, "number", left, right),
                unit=units.pop() if len(units) == 1 and not (same and right.unit) else None,
                additive=False if same else left.additive or right.additive,
            )
        return left

    def negative(self) -> Compiled:
        at = self.at
        if self.sign("-", "−"):
            self.depth += 1
            if self.depth > MAX_DEPTH:
                raise FormulaError("Cette formule a trop de signes à la suite.", at)
            found = self.negative()
            self.depth -= 1
            self.need(found, "number", at)
            return replace(found, sql=f"(- {found.sql})", kind="number")
        return self.atom()

    def atom(self) -> Compiled:
        self.skip()
        at = self.at
        if at >= len(self.text):
            raise FormulaError("La formule s'arrête trop tôt.", at)
        if self.sign("("):
            found = self.either()
            self.expect(")", "Il manque une parenthèse fermante.")
            return found
        if number := NUMBER.match(self.text, at):
            self.at = number.end()
            value = float(number[0].replace(",", "."))
            if not isfinite(value):
                raise FormulaError("Ce nombre est trop grand.", at)
            return Compiled(f"{value!r}::DOUBLE", "number")
        for opening, closing in (('"', '"'), ("«", "»"), ("“", "”")):
            if self.sign(opening):
                end = self.text.find(closing, self.at)
                if end < 0:
                    raise FormulaError("Il manque un guillemet fermant.", at)
                content = self.text[self.at : end].strip()
                self.at = end + 1
                return Compiled(f"{_literal(content)}::VARCHAR", "text")
        if self.sign("["):
            end = self.text.find("]", self.at)
            if end < 0:
                raise FormulaError("Il manque un crochet fermant.", at)
            name = self.text[self.at : end].strip()
            self.at = end + 1
            return self.column(name, at)
        return self.named(at)

    def named(self, at: int) -> Compiled:
        """Une fonction, ou un nom de colonne écrit sans crochets."""
        found = WORD.match(self.plain, at)
        if found and found[0] in FUNCTIONS:
            self.at = found.end()
            if self.sign("("):
                return self.call(found[0], at)
            self.at = at
        for name, i in self.names:
            end = at + len(name)
            if name and self.plain.startswith(name, at) and not self.plain[end : end + 1].isalnum():
                self.at = end
                return self.column(self.columns[i].name, at)
        rest = re.split(r"[-+*/();=<>]", self.text[at:], maxsplit=1)[0].strip() or self.text[at]
        raise FormulaError(f"Aucune colonne ne s'appelle « {rest[:60]} ».", at)

    def column(self, name: str, at: int) -> Compiled:
        wanted = _key(name)
        i = next((i for known, i in self.names if known == wanted), None)
        if i is None:
            raise FormulaError(f"Aucune colonne ne s'appelle « {name[:60]} ».", at)
        column, kind = self.columns[i], self.kinds[i]
        plain = plain_name(column.name)
        averaged = column.unit == "%" or AVERAGED.search(plain)
        additive = column.additive if column.additive is not None else (
            bool(ADDITIVE.search(plain)) and not averaged
        )  # fmt: skip
        sql = f"{column.id}::DOUBLE" if kind == "number" else column.id
        return Compiled(
            sql, kind, column.unit if kind == "number" else None, kind == "number" and additive,
            False, frozenset({column.index}) | column.sources,
        )  # fmt: skip

    def call(self, name: str, at: int) -> Compiled:
        parts = [self.either()]
        while self.sign(";"):
            parts.append(self.either())
        self.skip()
        if self.text.startswith(",", self.at):
            raise FormulaError("Séparez les éléments par un point-virgule.", self.at)
        self.expect(")", "Il manque une parenthèse fermante.")
        wanted, build = FUNCTIONS[name]
        if len(parts) not in wanted:
            count = " ou ".join(map(str, wanted))
            raise FormulaError(f"« {name} » attend {count} élément{'s' * (count != '1')}.", at)
        return build(self, parts, at)

    def need(self, found: Compiled, kind: str, at: int) -> None:
        if found.kind != kind and not (kind == "number" and found.kind == "year"):
            raise FormulaError(f"Il faut {NAMES[kind]} ici, pas {NAMES[found.kind]}.", at)


def _joined(sql: str, kind: str, *parts: Compiled) -> Compiled:
    if len(sql) > MAX_SQL:  # certaines fonctions répètent leur contenu
        raise FormulaError("Cette formule est trop compliquée. Faites-la en deux colonnes.")
    sources = frozenset[int]().union(*(part.sources for part in parts))
    return Compiled(sql, kind, None, False, all(part.constant for part in parts), sources)


type Builder = Callable[[_Reader, list[Compiled], int], Compiled]


def _round(reader: _Reader, parts: list[Compiled], at: int) -> Compiled:
    for part in parts:
        reader.need(part, "number", at)
    digits = "0"
    if len(parts) == 2:
        if not parts[1].constant:
            raise FormulaError("Le nombre de décimales doit être écrit en chiffres.", at)
        digits = f"least(greatest({parts[1].sql}, -6), 6)::INTEGER"
    return replace(parts[0], sql=f"round({parts[0].sql}, {digits})", kind="number")


def _plain(function: str) -> Builder:
    def build(reader: _Reader, parts: list[Compiled], at: int) -> Compiled:
        for part in parts:
            reader.need(part, "number", at)
        # Une case vide rend le résultat vide : least et greatest l'ignoreraient.
        filled = " AND ".join(f"{part.sql} IS NOT NULL" for part in parts)
        cells = ", ".join(part.sql for part in parts)
        return replace(
            _joined(f"CASE WHEN {filled} THEN {function}({cells}) END", "number", *parts),
            unit=parts[0].unit,
            additive=all(part.additive for part in parts),
        )

    return build


def _days(reader: _Reader, parts: list[Compiled], at: int) -> Compiled:
    for part in parts:
        reader.need(part, "date", at)
    end, start = parts
    return _joined(
        f"date_diff('day', {start.sql}::DATE, {end.sql}::DATE)::DOUBLE", "number", *parts
    )


def _calendar(sql: str, kind: str = "text") -> Builder:
    def build(reader: _Reader, parts: list[Compiled], at: int) -> Compiled:
        reader.need(parts[0], "date", at)
        return _joined(sql.format(parts[0].sql), kind, *parts)

    return build


def _slice(reader: _Reader, parts: list[Compiled], at: int) -> Compiled:
    """« 20 à 30 » : la première borne est comprise, pas la seconde."""
    for part in parts:
        reader.need(part, "number", at)
    value, step = parts
    if not step.constant:
        raise FormulaError("La taille des tranches doit être écrite en chiffres.", at)
    low = f"floor({value.sql} / nullif(abs({step.sql}), 0)) * abs({step.sql})"

    def written(number: str) -> str:
        exact = f"try_cast(round({number}, 6) AS DECIMAL(38, 6))::VARCHAR"
        return f"regexp_replace({exact}, '\\.?0+$', '')"

    return _joined(
        f"CASE WHEN abs({low}) < 1e15 THEN replace({written(low)} || ' à ' ||"
        f" {written(f'{low} + abs({step.sql})')}, '.', ',') END",
        "text", *parts,
    )  # fmt: skip


def _when(reader: _Reader, parts: list[Compiled], at: int) -> Compiled:
    condition, yes, no = parts
    reader.need(condition, "flag", at)
    if yes.kind != no.kind and not {yes.kind, no.kind} <= {"number", "year"}:
        raise FormulaError("Les deux résultats de « si » doivent être du même genre.", at)
    # Une condition sans réponse donne une case vide, pas le second résultat.
    kind = yes.kind if yes.kind == no.kind else "number"
    values = [part for part in (yes, no) if not part.constant]
    return replace(
        _joined(
            f"CASE WHEN {condition.sql} THEN {yes.sql} WHEN NOT {condition.sql} THEN {no.sql} END",
            kind, *parts,
        ),
        constant=False,
        unit=yes.unit or no.unit,
        additive=bool(values) and all(part.additive for part in values),
    )  # fmt: skip


def _not(reader: _Reader, parts: list[Compiled], at: int) -> Compiled:
    reader.need(parts[0], "flag", at)
    return replace(parts[0], sql=f"(NOT {parts[0].sql})")


def _empty(reader: _Reader, parts: list[Compiled], at: int) -> Compiled:
    return _joined(f"({parts[0].sql} IS NULL)", "flag", *parts)


def _choice(values: Sequence[str], part: str) -> str:
    listed = ", ".join(_literal(value) for value in values)
    return f"([{listed}])[{part}({{0}})]"


FUNCTIONS: dict[str, tuple[tuple[int, ...], Builder]] = {
    "arrondi": ((1, 2), _round),
    "abs": ((1,), _plain("abs")),
    "min": ((2, 3, 4), _plain("least")),
    "max": ((2, 3, 4), _plain("greatest")),
    "jours": ((2,), _days),
    "annee": ((1,), _calendar("year({0})::DOUBLE", "year")),
    "mois": ((1,), _calendar(_choice(MONTHS, "month"))),
    "jour": ((1,), _calendar(_choice(WEEKDAYS, "isodow"))),
    "trimestre": ((1,), _calendar("'trimestre ' || quarter({0})")),
    "tranche": ((2,), _slice),
    "si": ((3,), _when),
    "non": ((1,), _not),
    "vide": ((1,), _empty),
}


def compile_formula(text: str, columns: Sequence[Column], converted: Sequence[bool]) -> Compiled:
    """Traduit une formule. Lève FormulaError si un mot, un type ou une colonne ne convient pas."""
    text = text.strip().removeprefix("=")
    if len(text) > MAX_LENGTH:
        raise FormulaError(f"Une formule a {MAX_LENGTH} caractères au maximum.")
    if not text.strip():
        raise FormulaError("Écrivez une formule.")
    kinds = [
        KINDS.get(c.type, "text") if ok else "text"
        for c, ok in zip(columns, converted, strict=True)
    ]
    found = _Reader(text, columns, kinds).read()
    if not found.sources:
        raise FormulaError("Utilisez au moins une colonne de votre fichier.")
    if found.kind == "date":
        raise FormulaError("Cette formule donne une date. Essayez mois(…) ou jours(… ; …).")
    return found


def check_name(name: str, columns: Sequence[Column]) -> str:
    name = " ".join(name.split())
    if not name or len(name) > MAX_NAME or not name.isprintable() or set(name) & set("[]"):
        raise FormulaError(f"Donnez un nom de 1 à {MAX_NAME} caractères, sans crochets.")
    if any(_key(c.name) == _key(name) for c in columns):
        raise FormulaError(f"Une colonne s'appelle déjà « {name} ».")
    return name


def with_value(found: Compiled, name: str, table: str) -> str:
    """La table, avec la nouvelle colonne. Un calcul impossible donne une case vide."""
    value = {
        "number": f"CASE WHEN isfinite({name}) THEN round({name}, 10) END",
        "year": f"{name}::BIGINT::VARCHAR",
        "text": f"nullif({name}::VARCHAR, '')",
        "flag": name,
    }[found.kind]
    return (
        f"SELECT * REPLACE ({value} AS {name}) FROM (SELECT *, {found.sql} AS {name} FROM {table})"
    )


def new_column(wanted: Computed, found: Compiled, columns: Sequence[Column]) -> Column:
    """Décrit la colonne. Personnelle si l'une de celles qu'elle utilise l'est."""
    marked = next((c.sensitive for c in columns if c.sensitive and c.index in found.sources), None)
    numeric = found.kind == "number"
    return Column(
        index=len(columns),
        name=check_name(wanted.name, columns),
        type=ColumnType.NUMBER if numeric
        else ColumnType.BOOLEAN if found.kind == "flag" else ColumnType.CATEGORY,
        filled=0,
        distinct=0,
        decimal="." if numeric else None,
        unit=found.unit if numeric else None,
        sensitive=marked,
        formula=wanted.formula.strip(),
        sources=found.sources,
        additive=(found.additive if wanted.total is None else wanted.total) if numeric else None,
    )  # fmt: skip


def add_computed(
    folder: Path, cleaned: Cleaned, wanted: Sequence[Computed], memory_limit: str = "200MB"
) -> Cleaned:
    """Ajoute les colonnes à clean.parquet. Une formule peut utiliser la colonne précédente."""
    if len(wanted) > MAX_COMPUTED:
        raise FormulaError(f"{MAX_COMPUTED} colonnes calculées au maximum.")
    columns, converted = list(cleaned.columns), list(cleaned.converted)
    path = folder / "clean.parquet"
    with connect(folder / "tmp", memory_limit) as db:
        db.execute(f"CREATE TABLE t AS FROM read_parquet('{quoted(path)}')")
        for one in wanted:
            found = compile_formula(one.formula, columns, converted)
            column = new_column(one, found, columns)
            try:
                db.execute(f"CREATE OR REPLACE TABLE t AS {with_value(found, column.id, 't')}")
            except duckdb.Error:
                message = f"« {column.name} » : ce calcul est impossible sur vos données."
                raise FormulaError(message) from None
            filled, distinct, whole = db.execute(
                f"SELECT count({column.id}), count(DISTINCT {column.id}),"
                + (f" bool_and({column.id} = trunc({column.id}) AND abs({column.id}) < 1e15)"
                   if column.type is ColumnType.NUMBER else " false")
                + " FROM t"
            ).fetchall()[0]  # fmt: skip
            if not filled:
                raise FormulaError(f"« {column.name} » est vide partout : vérifiez la formule.")
            if whole:
                db.execute(f"ALTER TABLE t ALTER {column.id} TYPE BIGINT")
            columns.append(replace(column, filled=filled, distinct=distinct))
            # Un texte n'a rien à convertir : il se comporte comme une catégorie du fichier.
            converted.append(column.type is not ColumnType.CATEGORY)
        new = folder / "clean-new.parquet"
        db.execute(
            f"COPY (FROM t ORDER BY n) TO '{quoted(new)}' (FORMAT parquet, COMPRESSION zstd)"
        )
    new.replace(path)
    return replace(cleaned, columns=tuple(columns), converted=tuple(converted))
