"""Colonnes calculées : le résultat est juste, et rien d'autre qu'une formule ne passe."""

import json
from pathlib import Path
from typing import Any

import duckdb
import pytest
from tamis_engine.cleaning import Decision
from tamis_engine.columns import Column, ColumnType
from tamis_engine.formula import Computed, FormulaError, compile_formula, with_value
from tamis_engine.pipeline import complete, prepare
from tamis_engine.rows import find_rows

COLUMNS = [
    Column(0, "Prix de vente", ColumnType.NUMBER, 3, 3, unit="fcfa"),
    Column(1, "Prix", ColumnType.NUMBER, 3, 3, unit="fcfa"),
    Column(2, "Quantité", ColumnType.NUMBER, 3, 3),
    Column(3, "Ville", ColumnType.CATEGORY, 3, 2),
    Column(4, "Commande", ColumnType.DATE, 3, 3),
    Column(5, "Livraison", ColumnType.DATE, 3, 3),
    Column(6, "Payé", ColumnType.BOOLEAN, 3, 2),
]
OK = [True] * len(COLUMNS)


def value(formula: str) -> Any:
    found = compile_formula(formula, COLUMNS, OK)
    with duckdb.connect() as db:
        db.execute(
            "CREATE TABLE t AS SELECT 1500 AS c0, 1000.5 AS c1, 0 AS c2, 'Abidjan' AS c3,"
            " DATE '2025-02-27' AS c4, TIMESTAMP '2025-03-02 08:00' AS c5, true AS c6"
        )
        return db.execute(f"SELECT c7 FROM ({with_value(found, 'c7', 't')})").fetchall()[0][0]


@pytest.mark.parametrize(
    ("formula", "expected"),
    [
        ("Prix de vente - Prix", 499.5),
        ("[Prix de vente] − [prix]", 499.5),  # signe moins typographique, majuscule oubliée
        ("= quantite * 2 + 1", 1),  # accents oubliés, signe égal d'Excel
        ("2 + 3 * 4 - Quantité", 14),
        ("(2 + 3) * 4 - Quantité", 20),
        ("-Prix de vente / 3", -500),
        ("Prix de vente / Quantité", None),  # division par zéro
        ("arrondi(Prix * 1,5 ; 1)", 1500.8),
        ("max(Prix ; Prix de vente ; 2000)", 2000),
        ("min(Prix ; Prix de vente)", 1000.5),
        ("jours(Livraison ; Commande)", 3),
        ("mois(Commande)", "février"),
        ("jour(Commande)", "jeudi"),
        ("annee(Commande)", "2025"),
        ("trimestre(Livraison)", "trimestre 1"),
        ("tranche(Prix ; 500)", "1000 à 1500"),
        ("tranche(Quantité ; 0,5)", "0 à 0,5"),
        ('si(Prix de vente > 1200 ; "Cher" ; "Abordable")', "Cher"),
        ('si(Ville = "ABIDJAN" et non(vide(Prix)) ; 1 ; 0)', 1),
        ("Payé = Payé", True),
        ("si(Payé ; Prix ; 0)", 1000.5),
    ],
)
def test_values(formula: str, expected: Any) -> None:
    assert value(formula) == expected


@pytest.mark.parametrize(
    ("formula", "part"),
    [
        ("", "Écrivez"),
        ("12 + 3", "au moins une colonne"),
        ("Prix +", "s'arrête trop tôt"),
        ("(Prix", "parenthèse"),
        ("Prix Prix", "Je ne comprends pas"),
        ("Prixx * 2", "Aucune colonne ne s'appelle « Prixx »"),
        ("[Marge]", "Aucune colonne"),
        ("Ville * 2", "Il faut un nombre ici, pas un texte"),
        ("Livraison - Commande", "jours("),
        ("Livraison", "donne une date"),
        ('Prix > "dix"', "comparer un nombre avec un texte"),
        ("min(Prix, 3)", "point-virgule"),
        ("jours(Commande)", "attend 2 éléments"),
        ("arrondi(Prix ; Quantité)", "en chiffres"),
        ('si(Payé ; 1 ; "non")', "même genre"),
        ("Prix; DROP TABLE t", "Je ne comprends pas"),
        ("read_csv(Prix)", "Aucune colonne"),
        ("(" * 40 + "Prix" + ")" * 40, "trop de parenthèses"),
        ("-" * 200 + "Prix", "trop de signes"),
        ("Prix" + " + Prix" * 60, "300 caractères"),
        ("tranche(tranche(Prix;1);1)", "Il faut un nombre"),
    ],
)
def test_refusals(formula: str, part: str) -> None:
    with pytest.raises(FormulaError) as error:
        compile_formula(formula, COLUMNS, OK)
    assert part in error.value.message


def test_texts_stay_texts() -> None:
    """Un texte de la formule ne peut pas sortir de ses guillemets."""
    trap = 'si(Payé ; "\'); DROP TABLE t; --" ; Ville)'
    assert value(trap) == "'); DROP TABLE t; --"


def test_nested_functions_do_not_explode() -> None:
    formula = "vide(Prix)"
    for _ in range(20):
        formula = f"si({formula};0>1;0<1)"
    with pytest.raises(FormulaError, match="trop compliquée|300 caractères"):
        compile_formula(formula, COLUMNS, OK)


def test_unit_and_total_are_guessed() -> None:
    money = compile_formula("Prix de vente * Quantité", COLUMNS, OK)
    assert (money.unit, money.additive) == ("fcfa", True)
    ratio = compile_formula("Prix / Prix de vente", COLUMNS, OK)
    assert (ratio.unit, ratio.additive) == (None, False)
    assert compile_formula("Prix de vente - Prix", COLUMNS, OK).unit == "fcfa"


def shop(folder: Path) -> Path:
    lines = ["Date;Ville;Téléphone;Prix;Coût;Quantité"]
    for i in range(240):
        town = ["Abidjan", "Bouaké", "abidjan"][i % 3]
        lines.append(
            f"{i % 28 + 1:02d}/{i % 12 + 1:02d}/2025;{town};07{i:08d};"
            f"{1000 + 7 * (i % 50)};{'' if i == 4 else 600 + i % 90};{i % 9 + 1}"
        )
    source = folder / "ventes.csv"
    source.write_text("\n".join(lines), encoding="utf-8")
    return source


def test_a_whole_analysis(tmp_path: Path) -> None:
    prepared = prepare(shop(tmp_path), tmp_path)
    answers = {c.id: Decision(c.kind == "merge") for c in prepared.corrections if not c.safe}
    result = complete(
        tmp_path, prepared, answers, name="ventes.csv",
        computed=[
            Computed("Marge", "(Prix - Coût) * Quantité"),
            Computed("Taux de marge", "Marge / (Prix * Quantité)", total=False),
            Computed("Gamme", 'si(Prix > 1200 ; "Haute" ; "Basse")'),
            Computed("Contact", "Téléphone"),
        ],
    )  # fmt: skip
    cube = json.loads((tmp_path / "cube.json").read_text("utf-8"))
    columns = {c["name"]: c for c in result["columns"]}
    assert columns["Marge"]["formula"] == "(Prix - Coût) * Quantité"
    assert (columns["Marge"]["total"], columns["Taux de marge"]["total"]) == (True, False)
    assert columns["Prix"]["total"] is None
    assert columns["Contact"]["sensitive"] == "numéro de téléphone"  # hérité de sa source
    assert "Contact" not in [c["name"] for c in cube["rows"]["columns"]]
    roles = {s.measure.label: s.measure.role for s in result["statistics"]}
    assert (roles["Marge"], roles["Taux de marge"]) == ("sum", "mean")
    # Une case vide rend le résultat vide, et le total se retrouve ligne par ligne.
    expected = sum((1000 + 7 * (i % 50) - 600 - i % 90) * (i % 9 + 1) for i in range(240) if i != 4)
    marge = next(s for s in result["statistics"] if s.measure.label == "Marge")
    assert (marge.total, marge.missing) == (expected, 1)
    # Ce que la personne a calculé se voit toujours, même si le fichier a déjà quatre mesures.
    shown = {m["label"]: m["id"] for m in cube["measures"]}
    assert {"Marge", "Taux de marge"} < set(shown)
    assert len(shown) <= 6
    assert "Gamme" in [d["label"] for d in cube["dimensions"]]
    found = find_rows(tmp_path / "rows.parquet", cube, measure=shown["Marge"])
    assert found["value"] == expected
    # Un prix et la gamme qui en est tirée ne font pas un constat.
    pairs = {
        (f["measure"]["label"], (f["dimension"] or {}).get("label")) for f in result["findings"]
    }
    assert ("Prix", "Gamme") not in pairs
    assert ("Marge", "Gamme") not in pairs
    header = (tmp_path / "clean.csv").read_text("utf-8-sig").splitlines()[0]
    assert header.endswith("Quantité;Marge;Taux de marge;Gamme;Contact")


@pytest.mark.parametrize(
    ("computed", "part"),
    [
        ([Computed("Prix", "Coût")], "s'appelle déjà"),
        ([Computed("[x]", "Coût")], "sans crochets"),
        ([Computed(" ", "Coût")], "Donnez un nom"),
        ([Computed(f"a{i}", "Coût") for i in range(6)], "5 colonnes calculées"),
        ([Computed("Vide", "Coût / 0")], "vide partout"),
    ],
)
def test_impossible_columns(tmp_path: Path, computed: list[Computed], part: str) -> None:
    with pytest.raises(FormulaError, match=part):
        complete(
            tmp_path, prepare(shop(tmp_path), tmp_path), None, name="ventes.csv", computed=computed
        )
