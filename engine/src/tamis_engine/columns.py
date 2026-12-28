"""Type proposé pour chaque colonne. L'utilisateur peut toujours le modifier."""

import re
from dataclasses import dataclass, replace
from enum import StrEnum

import duckdb

from tamis_engine.sql import THOUSANDS

# Part des valeurs remplies qui doivent suivre un type pour que la colonne le reçoive.
TYPE_SHARE = 0.8
PHONE = r"(\+|00)?\d{1,3}?([ .-]?\d{2}){4,5}"


class ColumnType(StrEnum):
    EMPTY = "empty"
    NUMBER = "number"
    DATE = "date"
    BOOLEAN = "boolean"
    CATEGORY = "category"
    IDENTIFIER = "identifier"  # code ou numéro : jamais additionné, zéros de tête gardés
    TEXT = "text"


@dataclass(frozen=True)
class Column:
    index: int
    name: str
    type: ColumnType
    filled: int
    distinct: int
    decimal: str | None = None  # "," ou "." pour un nombre
    month_first: bool = False  # date écrite mois/jour
    ambiguous: bool = False  # nombre ou date lisible de deux façons
    unit: str | None = None
    sensitive: str | None = None  # raison du signalement
    formula: str | None = None  # colonne calculée : absente du fichier reçu
    sources: frozenset[int] = frozenset()  # colonnes dont elle dépend
    additive: bool | None = None  # s'additionne ; None : deviné d'après le nom

    @property
    def id(self) -> str:
        return f"c{self.index}"

    @property
    def value_sql(self) -> str:
        """Expression SQL de la valeur lue ; NULL si elle ne suit pas le type."""
        match self.type:
            case ColumnType.NUMBER:
                style = "comma" if self.decimal == "," else "point"
                return f"number_{style}(bare({self.id}))"
            case ColumnType.DATE:
                return f"read_date({self.id}, {str(self.month_first).lower()})"
            case ColumnType.BOOLEAN:
                return f"read_flag({self.id})"
            case _:
                return self.id


@dataclass(frozen=True)
class TypeChoice:
    """Type imposé par l'utilisateur, qui remplace la proposition."""

    type: ColumnType
    decimal: str | None = None
    month_first: bool | None = None


def choose(db: duckdb.DuckDBPyConnection, column: Column, choice: TypeChoice) -> Column:
    row = db.execute(f"""
        SELECT count(*) FILTER (is_comma(bare({column.id})) AND NOT is_point(bare({column.id}))),
               count(*) FILTER (is_point(bare({column.id})) AND NOT is_comma(bare({column.id}))),
               mode(nullif(unit({column.id}), '')) FROM data
    """).fetchone()  # noqa: S608
    assert row is not None  # noqa: S101
    comma, point, unit = row
    number, date = choice.type is ColumnType.NUMBER, choice.type is ColumnType.DATE
    same = choice.type is column.type
    answered = choice.decimal is not None if number else choice.month_first is not None
    decimal = choice.decimal or column.decimal or ("," if comma > point else ".")
    month_first = column.month_first if choice.month_first is None else choice.month_first
    return replace(
        column,
        type=choice.type,
        decimal=decimal if number else None,
        month_first=month_first if date else False,
        ambiguous=column.ambiguous and same and not answered,
        unit=unit if number else None,
    )


ID_NAME = re.compile(
    r"\b(id|ids|identifiant|code|ref|reference|matricule|numero|num|no|n°|cle|uuid|sku|cp)\b"
    r"|code postal|_id$|^id_"
)
SENSITIVE_NAMES = {
    r"\be?-?mails?\b|courriel": "adresse email",
    r"telephone|\btel\b|portable|\bmobile\b|\bphone\b|whatsapp": "numéro de téléphone",
    r"\bprenoms?\b|\bnoms?( de famille| complet| et prenoms?)?$|\b(first|last|full)[ _]?name\b"
    r"|\bnoms?[ _]((du|de la|des?|de l'?)[ _]?)?(client|patient|eleve|etudiant|chauffeur|employe"
    r"|salarie|vendeur|agent|beneficiaire|assure|parent|medecin|contact|responsable|titulaire)"
    r"|\b(client|customer|patient|employee|student)[ _]name\b": "nom de personne",
    r"\badresse\b|\baddress\b": "adresse postale",
    r"naissance|\bbirth": "date de naissance",
    r"\biban\b|\brib\b|carte bancaire": "coordonnées bancaires",
    r"\bcni\b|passeport|securite sociale|\bnss\b": "numéro d'identité",
    r"\bdiagnostic\b|maladie|pathologie|groupe sanguin|religion|ethnie": "donnée très sensible",
}


def plain_name(name: str) -> str:
    table = str.maketrans("àâäéèêëîïôöùûüç", "aaaeeeeiioouuuc")
    return re.sub(r"[_\-.]+", " ", name.lower().translate(table)).strip()


def detect(db: duckdb.DuckDBPyConnection, index: int, name: str) -> Column:
    """Lit la table « data », dont les cellules sont déjà débarrassées des espaces inutiles."""
    c = f"c{index}"
    row = db.execute(f"""
        WITH t AS (SELECT {c} AS v, count(*) AS total FROM data WHERE {c} IS NOT NULL GROUP BY 1),
             s AS (SELECT v, total, bare(v) AS b, unit(v) AS u, date_style(v) AS s FROM t),
             v AS (SELECT *, CASE WHEN s IS NOT NULL THEN read_date(v, false) END AS dmy,
                             CASE WHEN s IS NOT NULL THEN read_date(v, true) END AS mdy FROM s)
        SELECT sum(total), count(*),
               sum(total) FILTER (is_comma(b) OR is_point(b)),
               sum(total) FILTER (is_comma(b) AND NOT is_point(b)),
               sum(total) FILTER (is_point(b) AND NOT is_comma(b)),
               sum(total) FILTER (regexp_full_match(b, '[+-]?{THOUSANDS}([.,]\\d{{3}})')),
               sum(total) FILTER (regexp_full_match(v, '0\\d+|\\d{{16,}}')),
               sum(total) FILTER (dmy IS NOT NULL OR mdy IS NOT NULL),
               sum(total) FILTER (dmy IS NOT NULL AND mdy IS NULL),
               sum(total) FILTER (mdy IS NOT NULL AND dmy IS NULL),
               sum(total) FILTER (dmy IS DISTINCT FROM mdy AND dmy IS NOT NULL AND mdy IS NOT NULL),
               sum(total) FILTER (is_flag(v)),
               sum(total) FILTER (regexp_full_match(v, '\\S*\\d\\S*') AND NOT contains(v, '@')),
               sum(total) FILTER (regexp_full_match(v, '[^@\\s]+@[^@\\s]+\\.\\w+')),
               sum(total) FILTER (regexp_full_match(v, '{PHONE}')
                                AND NOT regexp_full_match(v, '[1-9]\\d*')),
               sum(length(v) * total) / sum(total), max_by(nullif(u, ''), total) FILTER (u <> '')
        FROM v
    """).fetchone()  # noqa: S608
    assert row is not None  # noqa: S101
    unit = row[-1]
    filled, distinct, numbers, comma, point, thousands, zeros, *others = (x or 0 for x in row[:-1])
    dates, dmy_only, mdy_only, two_ways, flags, codes, emails, phones, length = others
    filled, distinct = int(filled), int(distinct)
    column = Column(index, name, ColumnType.TEXT, filled, distinct)
    if not filled:
        return replace(column, type=ColumnType.EMPTY)

    plain = plain_name(name)
    reasons = [why for pattern, why in SENSITIVE_NAMES.items() if re.search(pattern, plain)]
    if emails >= filled / 2:
        reasons.insert(0, "adresse email")
    elif phones >= filled / 2:
        reasons.insert(0, "numéro de téléphone")
    column = replace(column, sensitive=reasons[0] if reasons else None)

    unique = distinct >= 0.95 * filled
    named_id = bool(ID_NAME.search(plain))
    if zeros >= max(1, 0.01 * filled) or phones >= filled / 2:
        return replace(column, type=ColumnType.IDENTIFIER)
    if numbers >= TYPE_SHARE * filled:
        if named_id:
            return replace(column, type=ColumnType.IDENTIFIER)
        # « 1.234 » seul peut valoir mille ou un : on retient mille, et on le signale.
        ambiguous = thousands > 0 and comma == point == 0 and thousands >= numbers / 2
        decimal = _thousands_style(db, c) if comma == point else "," if comma > point else "."
        return replace(
            column, type=ColumnType.NUMBER, decimal=decimal, ambiguous=ambiguous, unit=unit
        )
    if dates >= TYPE_SHARE * filled:
        conflict = (dmy_only > 0) == (mdy_only > 0)
        return replace(
            column,
            type=ColumnType.DATE,
            month_first=mdy_only > dmy_only,
            ambiguous=two_ways > 0 and conflict,
        )
    if flags >= TYPE_SHARE * filled:
        return replace(column, type=ColumnType.BOOLEAN)
    if (named_id or codes >= 0.95 * filled) and unique and codes >= TYPE_SHARE * filled:
        return replace(column, type=ColumnType.IDENTIFIER)
    if length <= 60 and distinct <= 1000 and distinct <= max(filled / 2, min(20, filled * 0.9)):
        return replace(column, type=ColumnType.CATEGORY)
    return column


def _thousands_style(db: duckdb.DuckDBPyConnection, c: str) -> str:
    """Sans autre indice, le signe placé avant trois chiffres sépare les milliers."""
    row = db.execute(f"""
        SELECT count(*) FILTER (regexp_matches(bare({c}), '\\d,\\d{{3}}$')),
               count(*) FILTER (regexp_matches(bare({c}), '\\d\\.\\d{{3}}$')) FROM data
    """).fetchone()  # noqa: S608
    assert row is not None  # noqa: S101
    return "," if row[1] > row[0] else "."
