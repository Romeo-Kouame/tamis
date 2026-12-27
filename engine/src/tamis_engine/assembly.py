"""Plusieurs tableaux pour une seule analyse : mis bout à bout, ou croisés par une colonne.

« stack » : des fichiers qui racontent la même chose à des moments différents (janvier, février…).
« join » : un second tableau qui décrit les valeurs du premier (ventes, puis produits).
Le croisement ne crée jamais de ligne : le second tableau doit avoir une seule ligne par valeur,
sinon les montants seraient comptés plusieurs fois.
"""

# ruff: noqa: S608 (seuls des noms c0, c1…, des nombres et des chemins protégés entrent dans le SQL)
import hashlib
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

import duckdb

from tamis_engine.columns import plain_name
from tamis_engine.database import connect
from tamis_engine.diagnosis import quoted
from tamis_engine.errors import FileRejected, SheetRequired
from tamis_engine.importer import Imported, import_file
from tamis_engine.readers import Limits
from tamis_engine.sql import MACROS

MAX_PARTS = 12
MAX_OPTIONS = 6
SAMPLE = 2_000
MIN_MATCHED = 0.3  # en dessous, la ressemblance est un hasard
ALIKE = 0.6  # part des colonnes en commun pour conseiller de mettre bout à bout
ORIGIN = "Fichier"


@dataclass(frozen=True)
class Part:
    path: Path
    name: str
    sheet: str | None = None


@dataclass(frozen=True)
class Loaded:
    part: Part
    imported: Imported
    raw: Path

    @property
    def label(self) -> str:
        """Ce qui distingue ce tableau des autres."""
        return self.part.name


@dataclass(frozen=True)
class Choice:
    mode: str  # stack ou join
    option: str | None = None  # « 0:3=1:0 » : la colonne 3 du tableau 0 et la 0 du tableau 1


@dataclass(frozen=True)
class JoinOption:
    id: str
    main: int
    main_column: str
    other: int
    other_column: str
    rows: int  # lignes du tableau principal
    matched: int  # parmi elles, celles qui trouvent leur correspondance
    unused: int  # lignes du second tableau que rien ne cite
    added: tuple[str, ...]  # colonnes apportées
    examples: tuple[str, ...]
    same_name: bool


class AssemblyRequired(Exception):
    """L'utilisateur doit dire comment réunir ses tableaux."""

    def __init__(self, plan: dict[str, Any]) -> None:
        super().__init__("Choisissez comment réunir les tableaux.")
        self.plan = plan


def assemble(
    parts: Sequence[Part],
    folder: Path,
    choice: Choice | None,
    *,
    automatic: bool = False,
    limits: Limits | None = None,
) -> Imported:
    """Écrit folder/raw.parquet à partir de tous les tableaux.

    Sans choix : lève AssemblyRequired avec les possibilités, ou suit le conseil si « automatic ».
    """
    limits = limits or Limits()
    if len(parts) > MAX_PARTS:
        raise FileRejected("too_many_files", f"{MAX_PARTS} fichiers au maximum par analyse.")
    loaded = [_load(part, folder / f"part-{i}", limits) for i, part in enumerate(parts)]
    with connect(folder / "tmp") as db:
        db.execute(MACROS)
        db.execute(KEY)
        if choice is None:
            plan = describe(db, loaded)
            if plan["recommended"] is None:
                raise FileRejected(
                    "nothing_in_common",
                    "Ces fichiers n'ont ni les mêmes colonnes, ni une colonne pour les relier."
                    " Analysez-les séparément.",
                )
            if not automatic:
                raise AssemblyRequired(plan)
            choice = _recommended(plan)
        if choice.mode == "stack":
            return _stack(db, loaded, folder, limits)
        option = next((o for o in _options(db, loaded) if o.id == choice.option), None)
        if option is None:
            raise FileRejected(
                "answers_mismatch", "Ce croisement n'existe plus. Relancez l'analyse."
            )
        return _join(db, loaded, option, folder, limits)


def _load(part: Part, folder: Path, limits: Limits) -> Loaded:
    folder.mkdir(exist_ok=True)
    try:
        imported = import_file(part.path, folder, limits, part.sheet)
    except SheetRequired as question:
        # Un classeur parmi plusieurs fichiers : sa première feuille remplie, dite à l'écran.
        imported = import_file(part.path, folder, limits, question.sheets[0])
    except FileRejected as error:
        raise FileRejected(error.code, f"« {part.name} » : {error.message}") from None
    return Loaded(part, imported, folder / "raw.parquet")


# --- Ce qui est possible ---


def _keys(columns: Sequence[str]) -> list[str]:
    """« Montant » et « MONTANT » sont la même colonne, sauf si un fichier a les deux."""
    keys: list[str] = []
    for name in columns:
        key = plain_name(name)
        keys.append(key if key and key not in keys else name)
    return keys


def _stacked(loaded: Sequence[Loaded]) -> dict[str, tuple[str, dict[int, int]]]:
    """Par colonne réunie : son nom, et sa place dans chaque tableau qui l'a."""
    found: dict[str, tuple[str, dict[int, int]]] = {}
    for i, one in enumerate(loaded):
        for place, key in enumerate(_keys(one.imported.columns)):
            found.setdefault(key, (one.imported.columns[place], {}))[1][i] = place
    return found


def describe(db: duckdb.DuckDBPyConnection, loaded: Sequence[Loaded]) -> dict[str, Any]:
    columns = _stacked(loaded)
    # La plus faible ressemblance avec le premier tableau décide : un seul intrus suffit à douter.
    first = set(_keys(loaded[0].imported.columns))
    others = [set(_keys(one.imported.columns)) for one in loaded[1:]]
    alike = min(len(first & keys) / len(first | keys) for keys in others)
    options = _options(db, loaded)
    joined = bool(options)
    recommended = None
    if alike >= ALIKE or (alike > 0 and not joined):
        recommended = "stack"
    elif joined:
        recommended = "join"
    return {
        "recommended": recommended,
        "files": [
            {
                "name": one.label, "sheet": one.imported.sheet, "rows": one.imported.rows,
                "columns": list(one.imported.columns),
            }
            for one in loaded
        ],
        "stack": {
            "rows": sum(one.imported.rows for one in loaded),
            "columns": [
                {"name": name, "files": sorted(places)} for name, places in columns.values()
            ],
        } if alike > 0 else None,
        "join": [asdict(option) for option in options],
    }  # fmt: skip


def _recommended(plan: dict[str, Any]) -> Choice:
    if plan["recommended"] == "stack":
        return Choice("stack")
    best = plan["join"][0]
    if not best["same_name"]:
        raise FileRejected(
            "assembly_unclear",
            "Plusieurs façons de croiser ces fichiers sont possibles. Choisissez « Je valide"
            " chaque étape » (mode `review`) pour montrer la bonne colonne.",
        )
    return Choice("join", best["id"])


# --- Mettre bout à bout ---


def _stack(
    db: duckdb.DuckDBPyConnection, loaded: Sequence[Loaded], folder: Path, limits: Limits
) -> Imported:
    columns = list(_stacked(loaded).values())
    names = [name for name, _ in columns]
    origin = _free(ORIGIN, names)
    _check_size(sum(one.imported.rows for one in loaded), len(names) + 1, limits)
    selects = []
    for i, one in enumerate(loaded):
        cells = [
            f"c{places[i]} AS c{k}" if i in places else f"NULL::VARCHAR AS c{k}"
            for k, (_, places) in enumerate(columns)
        ]
        label = one.label.replace("'", "''")
        selects.append(
            f"SELECT {i} AS p, n AS line, {', '.join(cells)}, '{label}' AS c{len(names)}"
            f" FROM read_parquet('{quoted(one.raw)}')"
        )
    # Les lignes sont renumérotées : le même numéro existe dans chaque fichier.
    _write(
        db,
        "SELECT row_number() OVER (ORDER BY p, line) AS n, * EXCLUDE (p, line)"
        f" FROM ({' UNION ALL '.join(selects)})",
        folder,
    )
    return _described(
        loaded, folder, [*names, origin],
        {"mode": "stack", "files": [one.label for one in loaded], "origin": origin},
    )  # fmt: skip


# --- Croiser ---

# Un code écrit « 007 » dans un fichier et « 7 » dans un tableur qui a mangé les zéros.
KEY = (
    "CREATE MACRO key(x) AS (WITH t AS (SELECT strip_accents(lower(tidy(x))) AS k) SELECT"
    r" CASE WHEN regexp_full_match(k, '0+\d+') THEN regexp_replace(k, '^0+', '') ELSE k END FROM t)"
)


def _unique(one: Loaded) -> str:
    """Les lignes différentes d'un tableau : une ligne recopiée par erreur n'en vaut qu'une."""
    return f"(SELECT DISTINCT * EXCLUDE (n) FROM read_parquet('{quoted(one.raw)}'))"


def _options(db: duckdb.DuckDBPyConnection, loaded: Sequence[Loaded]) -> list[JoinOption]:
    if len(loaded) != 2:
        return []
    found: list[JoinOption] = []
    for main, other in ((0, 1), (1, 0)):
        a, b = loaded[main], loaded[other]
        for right in _reference_columns(db, b):
            db.execute(
                f"CREATE OR REPLACE TEMP TABLE known AS SELECT key(c{right}) AS k"
                f" FROM {_unique(b)} WHERE key(c{right}) IS NOT NULL"
            )
            for left in range(len(a.imported.columns)):
                if option := _matched(db, a, b, main, other, left, right):
                    found.append(option)
    found.sort(key=lambda o: (not o.same_name, -o.matched / max(1, o.rows), o.main, o.id))
    # Les deux sens d'un même lien : celui qui garde le plus de lignes est le bon tableau principal.
    best: dict[frozenset[tuple[int, str]], JoinOption] = {}
    for option in found:
        pair = frozenset({(option.main, option.main_column), (option.other, option.other_column)})
        if pair not in best or option.rows > best[pair].rows:
            best[pair] = option
    kept = sorted(
        best.values(), key=lambda o: (not o.same_name, -o.matched / max(1, o.rows), o.main, o.id)
    )
    return kept[:MAX_OPTIONS]


def _reference_columns(db: duckdb.DuckDBPyConnection, one: Loaded) -> list[int]:
    """Les colonnes qui ont une valeur différente à chaque ligne : elles désignent chaque ligne."""
    width = len(one.imported.columns)
    if width < 2:  # rien à apporter
        return []
    cells = ", ".join(f"count(key(c{i})), count(DISTINCT key(c{i}))" for i in range(width))
    rows, *counts = db.execute(f"SELECT count(*), {cells} FROM {_unique(one)}").fetchall()[0]
    if rows < 0.8 * one.imported.rows:  # tant de lignes pareilles : des opérations, pas une liste
        return []
    return [
        i for i in range(width)
        if counts[2 * i] >= max(2, 0.5 * rows) and counts[2 * i] == counts[2 * i + 1]
    ][:15]  # fmt: skip


def _matched(
    db: duckdb.DuckDBPyConnection,
    a: Loaded,
    b: Loaded,
    main: int,
    other: int,
    left: int,
    right: int,
) -> JoinOption | None:
    source = f"read_parquet('{quoted(a.raw)}')"
    names = a.imported.columns[left], b.imported.columns[right]
    same = plain_name(names[0]) == plain_name(names[1])
    step = max(1, a.imported.rows // SAMPLE)
    filled, hits, distinct = db.execute(
        f"SELECT count(k), count(k) FILTER (k IN (SELECT k FROM known)),"
        f" count(DISTINCT k) FILTER (k IN (SELECT k FROM known))"
        f" FROM (SELECT key(c{left}) AS k FROM {source} WHERE n % {step} = 0)"
    ).fetchall()[0]
    if not filled or distinct < 2 or hits < (MIN_MATCHED if same else 0.6) * filled:
        return None
    matched = db.execute(
        f"SELECT count(*) FROM {source} WHERE key(c{left}) IN (SELECT k FROM known)"
    ).fetchall()[0][0]
    unused = db.execute(
        f"SELECT count(*) FROM known WHERE k NOT IN (SELECT key(c{left}) FROM {source}"
        f" WHERE key(c{left}) IS NOT NULL)"
    ).fetchall()[0][0]
    examples = db.execute(
        f"SELECT tidy(c{left}) FROM {source} WHERE key(c{left}) IN (SELECT k FROM known)"
        " GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 3"
    ).fetchall()
    return JoinOption(
        id=f"{main}:{left}={other}:{right}",
        main=main,
        main_column=names[0],
        other=other,
        other_column=names[1],
        rows=a.imported.rows,
        matched=matched,
        unused=unused,
        added=tuple(name for i, name in enumerate(b.imported.columns) if i != right),
        examples=tuple(row[0] for row in examples),
        same_name=same,
    )


def _join(
    db: duckdb.DuckDBPyConnection,
    loaded: Sequence[Loaded],
    option: JoinOption,
    folder: Path,
    limits: Limits,
) -> Imported:
    a, b = loaded[option.main], loaded[option.other]
    left = a.imported.columns.index(option.main_column)
    right = b.imported.columns.index(option.other_column)
    names = list(a.imported.columns)
    cells = [f"a.c{i}" for i in range(len(names))]
    for i, name in enumerate(b.imported.columns):
        if i != right:
            cells.append(f"b.c{i} AS c{len(names)}")
            names.append(_free(name, names, Path(b.label).stem))
    _check_size(a.imported.rows, len(names), limits)
    _write(
        db,
        f"SELECT a.n, {', '.join(cells)} FROM read_parquet('{quoted(a.raw)}') a"
        f" LEFT JOIN {_unique(b)} b ON key(a.c{left}) = key(b.c{right})",
        folder,
    )
    return _described(
        loaded, folder, names,
        {
            "mode": "join", "files": [a.label, b.label],
            "columns": [option.main_column, option.other_column],
            "rows": option.rows, "matched": option.matched, "unused": option.unused,
        },
    )  # fmt: skip


# --- Commun ---


def _free(name: str, used: Sequence[str], origin: str = "") -> str:
    """Un nom que personne ne porte déjà : « Prix (produits) »."""
    taken = {other.lower() for other in used}
    options = [name, f"{name} ({origin})"[:100]] if origin else [name]
    options += [f"{name} ({i})" for i in range(2, len(used) + 3)]
    return next(option for option in options if option.lower() not in taken)


def _check_size(rows: int, width: int, limits: Limits) -> None:
    if width > limits.columns:
        raise FileRejected(
            "too_many_columns",
            f"Réunis, ces fichiers ont {width} colonnes, pour {limits.columns} au maximum.",
        )
    if rows * width > limits.cells:
        raise FileRejected(
            "too_many_cells", "Réunis, ces fichiers ont trop de cellules. Enlevez-en un."
        )


def _write(db: duckdb.DuckDBPyConnection, query: str, folder: Path) -> None:
    target = quoted(folder / "raw.parquet")
    db.execute(f"COPY ({query} ORDER BY n) TO '{target}' (FORMAT parquet, COMPRESSION zstd)")


def _described(
    loaded: Sequence[Loaded], folder: Path, names: Sequence[str], how: dict[str, Any]
) -> Imported:
    with connect(folder / "tmp") as db:
        rows = db.execute(
            f"SELECT count(*) FROM read_parquet('{quoted(folder / 'raw.parquet')}')"
        ).fetchall()[0][0]
    first = loaded[0].imported
    digest = hashlib.sha256("".join(one.imported.sha256 for one in loaded).encode())
    return replace(
        first,
        columns=tuple(names),
        rows=rows,
        sha256=digest.hexdigest(),
        sheet=None,
        skipped_top_rows=0,
        short_rows=sum(one.imported.short_rows for one in loaded),
        overflow_rows=(),
        assembled=how,
    )
