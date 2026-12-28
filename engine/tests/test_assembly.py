"""Réunir des fichiers : rien ne se perd, rien ne se compte deux fois."""

import json
from pathlib import Path
from typing import Any

import duckdb
import pytest
from tamis_engine.assembly import AssemblyRequired, Choice, Part, assemble
from tamis_engine.errors import FileRejected
from tamis_engine.importer import Imported
from tamis_engine.pipeline import complete, prepare


def write(folder: Path, name: str, text: str) -> Part:
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return Part(path, name)


def table(folder: Path) -> list[tuple[Any, ...]]:
    with duckdb.connect() as db:
        return db.execute(f"FROM '{(folder / 'raw.parquet').as_posix()}' ORDER BY n").fetchall()


def plan(parts: list[Part], folder: Path) -> dict[str, Any]:
    with pytest.raises(AssemblyRequired) as asked:
        assemble(parts, folder, None)
    return asked.value.plan


def months(folder: Path) -> list[Part]:
    return [
        write(folder, "janvier.csv", "Date;Ville;Montant\n01/01/2025;Abidjan;10\n02/01/2025;;20\n"),
        write(folder, "fevrier.csv", "MONTANT,ville,date,Note\n30,Bouaké,01/02/2025,ok\n"),
    ]


def test_months_are_stacked_by_name(tmp_path: Path) -> None:
    parts = months(tmp_path)
    found = plan(parts, tmp_path)
    assert found["recommended"] == "stack"
    assert found["stack"]["rows"] == 3
    assert found["stack"]["columns"][3] == {"name": "Note", "files": [1]}
    imported = assemble(parts, tmp_path, Choice("stack"))
    assert imported.columns == ("Date", "Ville", "Montant", "Note", "Fichier")
    assert table(tmp_path) == [
        (1, "01/01/2025", "Abidjan", "10", None, "janvier.csv"),
        (2, "02/01/2025", None, "20", None, "janvier.csv"),
        (3, "01/02/2025", "Bouaké", "30", "ok", "fevrier.csv"),
    ]


def test_a_column_already_named_file(tmp_path: Path) -> None:
    parts = [write(tmp_path, f"{i}.csv", f"Fichier;x\na{i};1\nb;2\n") for i in range(3)]
    assert assemble(parts, tmp_path, Choice("stack")).columns == ("Fichier", "x", "Fichier (2)")


def shop(folder: Path) -> list[Part]:
    sales = "".join(f"{i % 28 + 1:02d}/03/2025;{i % 5 + 1:03d};{i}\n" for i in range(100))
    # « 007 » d'un côté, « 7 » de l'autre ; une ligne recopiée ; un produit jamais vendu.
    lines = ["1;Boisson;5", "2;Épicerie;5", "2;Épicerie;5", "3;Boisson;5", "4;;5", "9;Rare;5"]
    products = "\n".join(["Code produit;Famille;Montant", *lines])
    return [
        write(folder, "produits.csv", products),
        write(folder, "ventes.csv", "Date;Code produit;Montant\n" + sales),
    ]


def test_a_reference_table_is_joined(tmp_path: Path) -> None:
    parts = shop(tmp_path)
    found = plan(parts, tmp_path)
    best = found["join"][0]
    # Les ventes sont le tableau principal, quel que soit l'ordre des fichiers.
    assert (best["main"], best["other"], best["main_column"]) == (1, 0, "Code produit")
    assert (best["rows"], best["matched"], best["unused"]) == (100, 80, 1)
    assert best["added"] == ("Famille", "Montant")
    imported = assemble(parts, tmp_path, Choice("join", best["id"]))
    assert imported.columns == (
        "Date", "Code produit", "Montant", "Famille", "Montant (produits)"
    )  # fmt: skip
    rows = table(tmp_path)
    assert len(rows) == 100  # jamais une ligne de plus, ni de moins
    assert sum(int(row[3]) for row in rows) == sum(range(100))
    assert rows[0][2:] == ("001", "0", "Boisson", "5")
    assert rows[4][2:] == ("005", "4", None, None)  # sans correspondance : gardée


def test_two_lists_with_repeats_are_never_joined(tmp_path: Path) -> None:
    """Croiser deux tableaux où la valeur se répète multiplierait les montants."""
    parts = [
        write(tmp_path, "a.csv", "Ville;Ventes\n" + "Abidjan;5\nBouaké;6\n" * 5),
        write(tmp_path, "b.csv", "Ville;Charges\n" + "Abidjan;1\nBouaké;2\nAbidjan;3\n" * 5),
    ]
    assert plan(parts, tmp_path)["join"] == []


def test_the_automatic_mode_follows_the_advice(tmp_path: Path) -> None:
    assert assemble(months(tmp_path), tmp_path, None, automatic=True).rows == 3
    joined = assemble(shop(tmp_path), tmp_path, None, automatic=True)
    assert joined.assembled is not None
    assert joined.assembled["mode"] == "join"


@pytest.mark.parametrize(
    ("second", "code"),
    [
        ("Pays;Capitale\nMali;Bamako\nGhana;Accra\n", "nothing_in_common"),
        ("", "empty_file"),
    ],
)
def test_files_that_cannot_be_joined(tmp_path: Path, second: str, code: str) -> None:
    parts = [
        write(tmp_path, "a.csv", "Nom;Note\nAwa;12\nYao;15\n"),
        write(tmp_path, "b.csv", second),
    ]
    with pytest.raises(FileRejected) as refused:
        assemble(parts, tmp_path, None, automatic=True)
    assert refused.value.code == code


def test_an_unknown_option_is_refused(tmp_path: Path) -> None:
    with pytest.raises(FileRejected):
        assemble(shop(tmp_path), tmp_path, Choice("join", "0:0=1:0;x"))


def test_a_name_with_quotes_stays_a_name(tmp_path: Path) -> None:
    parts = months(tmp_path)
    parts[0] = Part(parts[0].path, "l'été ; DROP TABLE.csv")
    assemble(parts, tmp_path, Choice("stack"))
    assert table(tmp_path)[0][-1] == "l'été ; DROP TABLE.csv"


def test_a_whole_analysis(tmp_path: Path) -> None:
    parts = shop(tmp_path)
    folder = tmp_path / "travail"
    folder.mkdir()
    prepared = prepare(parts[0].path, folder, parts=parts, automatic=True)
    result = complete(folder, prepared, None, name="ventes")
    assert result["source"]["assembled"]["matched"] == 80
    preview = json.loads((folder / "preview.json").read_text("utf-8"))
    assert preview["assembled"]["mode"] == "join"
    # Reprise après une pause : le tableau réuni est relu, pas refait.
    again: Imported = prepare(parts[0].path, folder).imported
    assert again == prepared.imported
