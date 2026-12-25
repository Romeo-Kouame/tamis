"""Critère de l'étape 3 : rien de risqué sans accord, original intact, résultat reproductible."""

import hashlib
import json
from pathlib import Path
from typing import Any

import duckdb
import pytest
from tamis_engine.cleaning import (
    Cleaned,
    Correction,
    CorrectionKind,
    Decision,
    InvalidDecisions,
    Method,
    Status,
    clean,
    propose,
)
from tamis_engine.columns import ColumnType, TypeChoice
from tamis_engine.diagnosis import Diagnosis, diagnose
from tamis_engine.importer import import_file

DATASETS = Path(__file__).parents[2] / "datasets"
FILES = ["ventes.csv", "consultations.xlsx", "notes.csv", "recoltes.csv", "livraisons.csv"]
YES, NO = Decision(True), Decision(False)


class Case:
    def __init__(self, folder: Path, path: Path, choices: dict[int, TypeChoice] | None = None):
        self.folder, self.path = folder, path
        self.diagnosis: Diagnosis = diagnose(folder, import_file(path, folder).columns, choices)
        self.corrections: list[Correction] = propose(folder, self.diagnosis)

    def clean(self, *accepted: str, **methods: Method) -> Cleaned:
        """Accepte les corrections citées, refuse les autres."""
        questions = [c.id for c in self.corrections if not c.safe]
        chosen = {id_.replace("_", "-"): Decision(True, m) for id_, m in methods.items()}
        assert {*accepted, *chosen} <= set(questions)
        answers = {id_: YES if id_ in accepted else chosen.get(id_, NO) for id_ in questions}
        return clean(self.folder, self.diagnosis, self.corrections, answers)

    def auto(self) -> Cleaned:
        return clean(self.folder, self.diagnosis, self.corrections, None)

    def values(self, column: int = 1) -> list[Any]:
        path = (self.folder / "clean.parquet").as_posix()
        query = f"SELECT c{column} FROM '{path}' ORDER BY n"  # noqa: S608
        return [row[0] for row in duckdb.sql(query).fetchall()]

    def get(self, kind: CorrectionKind) -> Correction:
        return next(c for c in self.corrections if c.kind is kind)

    def kinds(self) -> set[CorrectionKind]:
        return {c.kind for c in self.corrections}


def case(folder: Path, *values: str, choice: TypeChoice | None = None) -> Case:
    """Une colonne à tester (c1), à côté d'un numéro qui rend chaque ligne unique."""
    path = folder / "source.csv"
    lines = "".join(f'{i}x;"{value}"\n' for i, value in enumerate(values))
    path.write_text(f"ligne;valeur\n{lines}", encoding="utf-8", newline="")
    return Case(folder, path, {1: choice} if choice else None)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --- Les trois critères, sur les cinq jeux ---


@pytest.mark.parametrize("name", FILES)
def test_nothing_risky_without_consent(name: str, tmp_path: Path) -> None:
    """Automatique ou tout refusé : même contenu que l'original, aux espaces et vides près."""
    this = Case(tmp_path, DATASETS / name)
    before = {p: digest(p) for p in (this.path, tmp_path / "raw.parquet")}
    refused = this.clean()
    first = digest(tmp_path / "clean.parquet")
    result = this.auto()
    assert digest(tmp_path / "clean.parquet") == first
    assert {p: digest(p) for p in before} == before

    assert result.rows == this.diagnosis.rows
    for cleaned, status in ((refused, Status.REFUSED), (result, Status.NOT_ANSWERED)):
        for entry, correction in zip(cleaned.journal, this.corrections, strict=True):
            assert entry.status is (Status.APPLIED if correction.safe else status)
            assert correction.safe or entry.count == 0

    with duckdb.connect() as db:
        for alias in ("raw", "clean"):
            path = (tmp_path / f"{alias}.parquet").as_posix()
            db.execute(f"CREATE VIEW {alias} AS FROM '{path}'")
        for i, converted in enumerate(result.converted):
            if converted:  # aucune valeur perdue
                query = f"SELECT (SELECT count(c{i}) FROM clean)"  # noqa: S608
                assert db.execute(query).fetchone() == (this.diagnosis.columns[i].filled,)
            else:  # aucune valeur différente
                query = f"""SELECT count(*) FROM raw JOIN clean USING (n)
                    WHERE clean.c{i} IS NOT NULL
                    AND regexp_replace(raw.c{i}, '\\s|\u00a0', '', 'g')
                        <> regexp_replace(clean.c{i}, '\\s|\u00a0', '', 'g')"""  # noqa: S608
                assert db.execute(query).fetchone() == (0,)


@pytest.mark.parametrize("name", FILES)
def test_everything_accepted(name: str, tmp_path: Path) -> None:
    outputs = ("clean.parquet", "changes.parquet", "journal.json")
    digests = []
    for folder in (tmp_path / "a", tmp_path / "l'autre"):
        folder.mkdir()
        this = Case(folder, DATASETS / name)
        result = this.clean(*(c.id for c in this.corrections if not c.safe))
        digests.append([digest(folder / output) for output in outputs])
    assert digests[0] == digests[1]

    duplicates = this.get(CorrectionKind.DUPLICATES)
    assert result.rows == this.diagnosis.rows - duplicates.count
    assert result.quality_after.score >= result.quality_before.score
    assert result.quality_after.validity == result.quality_after.uniqueness == 100
    for column, converted in zip(result.columns, result.converted, strict=True):
        expected = {ColumnType.NUMBER, ColumnType.DATE, ColumnType.BOOLEAN}
        assert converted is (column.type in expected), column.name


# --- Proposer ---


def test_each_correction_explains_itself(tmp_path: Path) -> None:
    this = Case(tmp_path, DATASETS / "recoltes.csv")
    assert len({c.id for c in this.corrections}) == len(this.corrections)
    assert all(c.title and c.reason and c.count for c in this.corrections)
    assert all(c.examples for c in this.corrections if not c.safe)
    # Les questions suivent les corrections automatiques
    assert [c.safe for c in this.corrections] == sorted(c.safe for c in this.corrections)[::-1]


def test_many_merges_make_one_question(tmp_path: Path) -> None:
    names = [f"{a}{b}ville" for a in "BDFG" for b in ("ongo", "aku", "iri")]
    this = case(tmp_path, *(v for n in names for v in (n, n, n, n.upper())))
    assert [c.id for c in this.corrections] == ["merge-1"]
    this.clean("merge-1")
    assert set(this.values()) == set(names)


def test_no_invented_identity(tmp_path: Path) -> None:
    path = tmp_path / "source.csv"
    rows = "".join(f"{i};a@example.org;{'ABC'[i % 3]}\n" for i in range(30))
    path.write_text(f"ligne;email;groupe\n{rows}30;;\n", encoding="utf-8")
    assert CorrectionKind.FILL not in Case(tmp_path, path).kinds()


# --- Appliquer ---


def test_ambiguous_dates_wait_for_an_answer(tmp_path: Path) -> None:
    this = case(tmp_path, "03/04/2025", "05/06/2025")
    assert this.kinds() == {CorrectionKind.AMBIGUOUS}
    this.auto()
    assert this.values() == ["03/04/2025", "05/06/2025"]
    this.clean(ambiguous_1=Method.DAY_FIRST)
    assert [str(v) for v in this.values()] == ["2025-04-03", "2025-06-05"]
    this.clean(ambiguous_1=Method.MONTH_FIRST)
    assert [str(v) for v in this.values()] == ["2025-03-04", "2025-05-06"]


def test_ambiguous_numbers(tmp_path: Path) -> None:
    this = case(tmp_path, "1.234", "5.678")
    this.clean(ambiguous_1=Method.DECIMAL_POINT)
    assert this.values() == [1.234, 5.678]
    this.clean(ambiguous_1=Method.DECIMAL_COMMA)
    assert this.values() == [1234, 5678]


def test_type_chosen_by_the_user(tmp_path: Path) -> None:
    chosen = case(tmp_path, "03/04/2025", choice=TypeChoice(ColumnType.DATE, month_first=True))
    assert chosen.kinds() == {CorrectionKind.CONVERT}
    chosen.auto()
    assert str(chosen.values()[0]) == "2025-03-04"
    text = case(tmp_path, "12", "13", choice=TypeChoice(ColumnType.TEXT))
    assert not text.corrections
    text.auto()
    assert text.values() == ["12", "13"]
    forced = case(tmp_path, "a", "b", "3", choice=TypeChoice(ColumnType.NUMBER))
    assert forced.get(CorrectionKind.INVALID).count == 2
    forced.auto()
    assert forced.values() == ["a", "b", "3"]


def test_unreadable_values(tmp_path: Path) -> None:
    this = case(tmp_path, *(str(i) for i in range(10, 20)), "1O")
    result = this.clean()
    assert result.converted == (False, False)
    assert this.values()[-1] == "1O"
    result = this.clean("invalid-1")
    assert result.converted == (False, True)
    assert this.values() == [*range(10, 20), None]


def test_time_of_day_is_kept(tmp_path: Path) -> None:
    this = case(tmp_path, "2025-11-15 10:47", "2025-11-16")
    this.auto()
    assert [str(v) for v in this.values()] == ["2025-11-15 10:47:00", "2025-11-16 00:00:00"]


def test_fill_ignores_outliers(tmp_path: Path) -> None:
    values = [str(10 + i % 5) for i in range(40)]
    this = case(tmp_path, *values, "90000", "")
    fill = this.get(CorrectionKind.FILL)
    assert [(o.method, o.value) for o in fill.options] == [
        (Method.MEDIAN, "12"),
        (Method.MEAN, "12"),
    ]
    this.clean("fill-1")
    assert this.values()[-2:] == [90000, 12]
    # Une case vidée comme inhabituelle n'est pas remplie : ce n'était pas annoncé.
    this.clean("fill-1", outliers_1=Method.CLEAR)
    assert this.values()[-2:] == [None, 12]
    assert this.clean("fill-1", outliers_1=Method.REMOVE_ROW).rows == 41


def test_fill_keeps_small_numbers(tmp_path: Path) -> None:
    this = case(tmp_path, *(f"0,00{i % 3 + 1}" for i in range(30)), "")
    this.clean("fill-1")
    assert this.values()[-1] == 0.002


def test_merge_with_an_apostrophe(tmp_path: Path) -> None:
    this = case(tmp_path, *["Côte d'Ivoire"] * 5, "cote d'ivoire", *["Ghana"] * 3)
    assert this.get(CorrectionKind.MERGE).target == "Côte d'Ivoire"
    this.clean("merge-1-1")
    assert this.values() == ["Côte d'Ivoire"] * 6 + ["Ghana"] * 3


def test_journal_keeps_every_change(tmp_path: Path) -> None:
    this = case(tmp_path, *["Abidjan"] * 4, " Bouaké", "Bouaké", "Bouaké", "ABIDJAN", "N/A")
    result = this.clean("merge-1-1")
    journal = json.loads((tmp_path / "journal.json").read_text("utf-8"))
    assert [(e["id"], e["status"], e["count"]) for e in journal] == [
        (e.id, e.status, e.count) for e in result.journal
    ]
    path = (tmp_path / "changes.parquet").as_posix()
    query = f"SELECT correction, n, before, after FROM '{path}' ORDER BY n"  # noqa: S608
    assert duckdb.sql(query).fetchall() == [
        ("trim-1", 6, " Bouaké", "Bouaké"),
        ("merge-1-1", 9, "ABIDJAN", "Abidjan"),
        ("markers-1", 10, "N/A", None),
    ]


@pytest.mark.parametrize(
    "answers",
    [
        {},
        {"invalid-1": YES, "autre": YES},
        {"invalid-1": YES, "convert-0": NO},
        {"invalid-1": Decision(True, Method.MEAN)},
    ],
)
def test_bad_answers_are_refused(tmp_path: Path, answers: dict[str, Decision]) -> None:
    this = case(tmp_path, *(str(i) for i in range(10, 20)), "1O")
    assert [c.id for c in this.corrections if not c.safe] == ["invalid-1"]
    with pytest.raises(InvalidDecisions):
        clean(tmp_path, this.diagnosis, this.corrections, answers)
    assert not (tmp_path / "clean.parquet").exists()
