import json
from pathlib import Path

import pytest
from tamis_engine.columns import Column, ColumnType
from tamis_engine.diagnosis import Diagnosis, IssueKind, diagnose
from tamis_engine.importer import import_file
from tamis_engine.pipeline import prepare


def run(folder: Path, text: str) -> Diagnosis:
    path = folder / "source.csv"
    path.write_text(text, encoding="utf-8", newline="")
    return diagnose(folder, import_file(path, folder).columns)


def column(folder: Path, name: str, *values: str) -> tuple[Column, Diagnosis]:
    """Une colonne à tester, à côté d'un numéro qui rend chaque ligne unique."""
    lines = "".join(f'{i}x;"{value}"\n' for i, value in enumerate(values))
    diagnosis = run(folder, f"ligne;{name}\n{lines}")
    return diagnosis.columns[1], diagnosis


def counts(diagnosis: Diagnosis) -> dict[IssueKind, int]:
    return {issue.kind: issue.count for issue in diagnosis.issues}


def fixes(diagnosis: Diagnosis, kind: IssueKind) -> dict[str | None, str | None]:
    return {
        e.value: e.suggestion
        for issue in diagnosis.issues if issue.kind is kind
        for e in issue.examples
    }  # fmt: skip


@pytest.mark.parametrize(
    ("values", "decimal", "unit", "ambiguous"),
    [
        (["12,5", "1 234,50", "3"], ",", None, False),
        (["1.234,50", "12,5"], ",", None, False),
        (["1,234.50", "0.125"], ".", None, False),
        (["1\u202f200 FCFA", "850 FCFA"], ".", "fcfa", False),
        (["12,5 %", "8%"], ",", "%", False),
        (["$12.50", "$1,200.00"], ".", "$", False),
        (["−4", "+5", "1e3"], ".", None, False),
        (["1.234", "5.678"], ",", None, True),
        (["1,234", "5,678"], ".", None, True),
    ],
)
def test_numbers(
    tmp_path: Path, values: list[str], decimal: str, unit: str | None, ambiguous: bool
) -> None:
    found, diagnosis = column(tmp_path, "montant", *values)
    assert (found.type, found.decimal, found.unit) == (ColumnType.NUMBER, decimal, unit)
    assert found.ambiguous is ambiguous
    assert IssueKind.WRONG_TYPE not in counts(diagnosis)


@pytest.mark.parametrize(
    ("values", "month_first", "ambiguous"),
    [
        (["03/04/2025", "25/12/2025"], False, False),
        (["03/04/2025", "12/25/2025"], True, False),
        (["03/04/2025", "05/06/2025"], False, True),
        (["2025-04-03", "2025-04-03T08:30:00Z"], False, False),
        (["3 avril 2025", "1er août 2025", "12 déc. 2025"], False, False),
        (["03/04/25", "25/12/99"], False, False),
    ],
)
def test_dates(tmp_path: Path, values: list[str], month_first: bool, ambiguous: bool) -> None:
    found, diagnosis = column(tmp_path, "jour", *values)
    assert found.type is ColumnType.DATE
    assert (found.month_first, found.ambiguous) == (month_first, ambiguous)
    assert IssueKind.WRONG_TYPE not in counts(diagnosis)


def test_date_suggestion_follows_the_column(tmp_path: Path) -> None:
    _, diagnosis = column(tmp_path, "jour", "12/25/2025", "04/03/2025", "3 avril 2025")
    assert fixes(diagnosis, IssueKind.DATE_FORMAT) == {"3 avril 2025": "2025-04-03"}


@pytest.mark.parametrize(
    ("name", "values", "expected"),
    [
        ("code postal", ["01000", "75011"], ColumnType.IDENTIFIER),
        ("zone", ["01000", "75011"], ColumnType.IDENTIFIER),
        ("compte", ["12345678901234567890", "22345678901234567890"], ColumnType.IDENTIFIER),
        ("numero", ["1", "2", "3"], ColumnType.IDENTIFIER),
        ("actif", ["Oui", "non", "OUI"], ColumnType.BOOLEAN),
        ("vide", ["", "N/A"], ColumnType.EMPTY),
        ("mixte", ["12", "abc", "def", "15"], ColumnType.TEXT),
    ],
)
def test_other_types(tmp_path: Path, name: str, values: list[str], expected: ColumnType) -> None:
    assert column(tmp_path, name, *values)[0].type is expected


@pytest.mark.parametrize(
    ("name", "value", "sensitive"),
    [
        ("contact", "awa@example.org", True),
        ("ligne directe", "+225 07 01 02 03 04", True),
        ("Prénom", "Awa", True),
        ("nom_client", "Koné", True),
        ("Nom du client", "Koné", True),
        ("Nom de l'élève", "Koné", True),
        ("customer_name", "Koné", True),
        ("Nom du produit", "Riz", False),
        ("Nom du département", "Lagunes", False),
        ("nombre", "12", False),
    ],
)
def test_personal_data(tmp_path: Path, name: str, value: str, sensitive: bool) -> None:
    assert bool(column(tmp_path, name, value, value)[0].sensitive) is sensitive


def test_variants(tmp_path: Path) -> None:
    towns = ["Abidjan"] * 30 + ["Bouaké"] * 10 + ["ABJ", "abidjan", "Abidjn", "BOUAKE"]
    _, diagnosis = column(tmp_path, "ville", *towns)
    assert fixes(diagnosis, IssueKind.VARIANT) == {
        "ABJ": "Abidjan", "abidjan": "Abidjan", "Abidjn": "Abidjan", "BOUAKE": "Bouaké",
    }  # fmt: skip


@pytest.mark.parametrize(
    "names",
    [
        ["Zone 1", "Zone 2"],  # les chiffres distinguent
        ["Niger", "Nigeria"],
        ["Homme", "Femme"],
        ["Анна", "Инна"],  # aucun alphabet n'est effacé
        ["C", "C++"],
    ],
)
def test_different_names_are_not_merged(tmp_path: Path, names: list[str]) -> None:
    _, diagnosis = column(tmp_path, "valeur", *(names * 10))
    assert IssueKind.VARIANT not in counts(diagnosis)


def test_a_wide_but_real_range_is_not_an_outlier(tmp_path: Path) -> None:
    amounts = [str(round(100 * 1.12**i)) for i in range(60)]
    _, diagnosis = column(tmp_path, "montant", *amounts)
    assert IssueKind.OUTLIER not in counts(diagnosis)


def test_quality_score_details(tmp_path: Path) -> None:
    """10 lignes, 3 colonnes : 1 vide sur 30, 1 type faux sur 29, 1 ville à variante sur 2."""
    towns = ["Man"] * 5 + ["Daloa"] * 4 + ["MAN"]
    prices = ["10", "12", "", "abc", "11", "13", "12", "10", "11", "12"]
    rows = "".join(f"r{i},{t},{p}\n" for i, (t, p) in enumerate(zip(towns, prices, strict=True)))
    quality = run(tmp_path, "ref,ville,prix\n" + rows).quality
    assert (quality.completeness, quality.validity) == (96, 96)
    assert (quality.consistency, quality.uniqueness) == (50, 100)
    assert quality.score == int(40 * 29 / 30 + 30 * 28 / 29 + 15 * 0.5 + 15)


def test_a_clean_file_scores_100(tmp_path: Path) -> None:
    rows = "".join(f"r{i},{'Man' if i % 2 else 'Daloa'},{i % 7 + 10}\n" for i in range(50))
    diagnosis = run(tmp_path, "ref,ville,prix\n" + rows)
    assert diagnosis.issues == ()
    assert diagnosis.quality.score == 100


def test_hostile_names_and_folder(tmp_path: Path) -> None:
    folder = tmp_path / "l'été"
    folder.mkdir()
    diagnosis = run(folder, '"x\'); DROP TABLE data; --","a""b"\n\'; SELECT 1,2\nz,3\n')
    assert diagnosis.rows == 2
    assert (folder / "issues.parquet").exists()


def test_resume_and_choices(tmp_path: Path) -> None:
    """L'import est réutilisé, et les colonnes sensibles choisies remplacent la détection."""
    source = tmp_path / "source"
    source.write_text(
        "Nom,Ville,Montant\n" + "".join(f"P{i},Abidjan,{i}\n" for i in range(40)), encoding="utf-8"
    )
    steps: list[str] = []
    first = prepare(source, tmp_path, progress=steps.append)
    assert steps == ["import", "diagnose", "propose"]
    assert [bool(c.sensitive) for c in first.diagnosis.columns] == [True, False, False]
    shown = json.loads((tmp_path / "preview.json").read_text(encoding="utf-8"))
    assert shown["columns"][2]["readable"] == {"number": 40, "date": 0, "boolean": 0}

    source.unlink()  # la reprise ne relit plus le fichier d'origine
    second = prepare(source, tmp_path, sensitive={1})
    assert second.imported == first.imported
    assert [bool(c.sensitive) for c in second.diagnosis.columns] == [False, True, False]
