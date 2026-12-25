"""Questions posées à un résultat : la bonne réponse, ou un refus. Jamais un chiffre à côté."""

from typing import Any

import pytest
from tamis_engine.ask import Unanswered, answer, chosen, read_question, suggestions

NBSP = "\u00a0"


@pytest.fixture
def cube() -> dict[str, Any]:
    """Six cases : deux mois, trois villes, deux canaux. Chaque total se vérifie de tête."""
    amounts = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0]
    return {
        "version": 1, "period": "month", "time_label": "Date",
        "periods": ["2025-01-01", "2025-02-01"],
        "dimensions": [
            {"id": "d1", "label": "Ville", "empty": 0, "others": 0,
             "values": [{"label": "Abidjan"}, {"label": "Bouaké"}, {"label": "San-Pédro"}]},
            {"id": "d2", "label": "Canal", "empty": 0, "others": 0,
             "values": [{"label": "A"}, {"label": "Site web"}]},
        ],
        "measures": [
            {"id": "m3", "label": "Montant", "role": "sum", "unit": "fcfa", "value": None},
            {"id": "m4", "label": "Prix unitaire", "role": "mean", "unit": None, "value": None},
            {"id": "r5_1", "label": "Livraison", "role": "rate", "unit": "%",
             "value": "En retard"},
        ],
        "cells": {
            "t": [0, 0, 0, 1, 1, 1],
            "d": [[0, 1, 2, 0, 1, 2], [0, 1, 0, 1, 0, 1]],
            "n": [10] * 6,
            "m": [
                {"sum": amounts, "count": [10] * 6},
                {"sum": [20.0] * 6, "count": [10] * 6},
                {"sum": [1.0, 2.0, 3.0, 1.0, 2.0, 3.0], "count": [10] * 6},
            ],
        },
    }  # fmt: skip


def reply(cube: dict[str, Any], question: str) -> dict[str, Any]:
    reading = read_question(cube, question)
    assert reading.sure, reading
    return answer(cube, reading)


@pytest.mark.parametrize(
    ("question", "measure", "by", "order", "first", "value"),
    [
        ("Quelle ville vend le plus ?", "m3", "d1", "max", "San-Pédro", 90),
        ("Quelle ville vend le moins ?", "m3", "d1", "min", "Abidjan", 50),
        ("QUELLE VILLE A LE PLUS GROS MONTANT", "m3", "d1", "max", "San-Pédro", 90),
        ("Montant par canal", "m3", "d2", "all", "Site web", 120),
        ("Montant total", "m3", None, "total", None, 210),
        ("Prix unitaire moyen à Bouake", "m4", None, "total", None, 2),
        ("Combien de ventes à San Pedro ?", "rows", None, "total", None, 20),
        ("Montant en février", "m3", None, "total", None, 150),
        ("Comment évolue le montant ?", "m3", "period", "all", "janvier 2025", 60),
        ("Quel mois a été le meilleur en montant ?", "m3", "period", "max", "janvier 2025", 60),
        ("Compare Abidjan et Bouaké en montant", "m3", "d1", "all", "Bouaké", 70),
        ("Montant du canal A par ville", "m3", "d1", "all", "Bouaké", 50),
    ],
)
def test_answers(
    cube: dict[str, Any], question: str, measure: str, by: str | None, order: str,
    first: str | None, value: float,
) -> None:  # fmt: skip
    found = reply(cube, question)
    assert (found["measure"], found["by"], found["order"]) == (measure, by, order)
    assert (found["items"][0]["label"], found["items"][0]["value"]) == (first, value)


def test_the_sentence_and_its_basis(cube: dict[str, Any]) -> None:
    found = reply(cube, "Quelle ville vend le plus ?")
    unit = f"{NBSP}FCFA"
    assert found["answer"] == (
        f"« Montant » : San-Pédro arrive en tête, avec 90{unit}, soit 42,9{NBSP}% du total."
        f" Viennent ensuite Bouaké (70{unit}) et Abidjan (50{unit})."
    )
    assert found["basis"] == "Calculé sur 60 lignes, de janvier 2025 à février 2025."
    evolution = reply(cube, "Comment évolue le montant ?")["answer"]
    assert "passe de 60" in evolution
    assert f"+150{NBSP}%" in evolution


def test_a_rate_is_not_a_filter(cube: dict[str, Any]) -> None:
    cube["dimensions"].append(
        {"id": "d5", "label": "Livraison", "empty": 0, "others": 0,
         "values": [{"label": "À l'heure"}, {"label": "En retard"}]}
    )  # fmt: skip
    cube["cells"]["d"].append([0, 1] * 3)
    found = reply(cube, "Quelle ville a le plus de livraisons en retard ?")
    assert (found["measure"], found["by"]) == ("r5_1", "d1")
    assert found["filters"] == {}
    assert found["items"][0]["value"] == pytest.approx(0.3)


@pytest.mark.parametrize(
    "question",
    [
        "Pourquoi Bouaké vend moins ?", "Quel sera le montant en mars ?", "Montant en 2019 ?",
        "Que dois-je arrêter ?", "Montant de plus de 5000 ?", "Montant en juillet",
    ],
)  # fmt: skip
def test_refusals(cube: dict[str, Any], question: str) -> None:
    with pytest.raises(Unanswered):
        read_question(cube, question)


@pytest.mark.parametrize(
    "question",
    ["Montant par vendeur", "Quelle ville a le plus de clients ?", "bonjour", "Montant pour CI"],
)
def test_a_word_left_aside_is_never_sure(cube: dict[str, Any], question: str) -> None:
    assert not read_question(cube, question).sure


def test_no_date_no_period(cube: dict[str, Any]) -> None:
    cube["periods"] = []
    cube["cells"]["t"] = [None] * 6
    with pytest.raises(Unanswered, match="pas de date"):
        read_question(cube, "Montant en février")
    assert reply(cube, "Montant total")["basis"] == "Calculé sur 60 lignes."


def test_categories_are_hidden_from_the_ai(cube: dict[str, Any]) -> None:
    masked = read_question(cube, "Que rapporte Bouaké, BOUAKÉ et San Pedro ?").masked
    assert masked == (
        "Que rapporte [une valeur de Ville], [une valeur de Ville] et [une valeur de Ville] ?"
    )


def test_the_choice_of_an_ai_keeps_the_filters(cube: dict[str, Any]) -> None:
    reading = read_question(cube, "Quel canal cartonne à Abidjan en février ?")
    assert not reading.sure
    found = answer(cube, chosen(reading, "m3", "d2", "max"))
    assert found["filters"] == {"d1": [0]}
    assert found["between"] == (1, 1)
    assert found["items"][0]["value"] == 40
    assert "Ville : Abidjan, février 2025" in found["basis"]


def test_grouped_and_empty_cells_are_not_ranked(cube: dict[str, Any]) -> None:
    ville = cube["dimensions"][0]
    ville["values"][2]["label"] = "Autres (4)"
    ville["others"] = 4
    cube["cells"]["d"][0][0] = None
    found = reply(cube, "Quelle ville vend le plus ?")
    assert [x["label"] for x in found["items"]] == ["Bouaké", "Abidjan"]
    assert found["notes"][0].startswith("30 lignes")


def test_a_small_group_is_flagged(cube: dict[str, Any]) -> None:
    cube["cells"]["n"] = [10, 10, 2, 10, 10, 2]
    assert "que 4 lignes" in reply(cube, "Quelle ville vend le plus ?")["notes"][0]


def test_suggestions_are_understood(cube: dict[str, Any]) -> None:
    asked = suggestions(cube)
    assert len(asked) == 4
    for question in asked:
        reply(cube, question)
    bare = {**cube, "measures": [], "dimensions": [], "periods": []}
    assert [reply(bare, q)["measure"] for q in suggestions(bare)] == ["rows"]


def test_one_word_is_enough_for_a_category(cube: dict[str, Any]) -> None:
    towns = cube["dimensions"][0]["values"]
    towns[2]["label"] = "Savon parfumé"
    reading = read_question(cube, "Montant du savon en janvier")
    assert reading.sure and reading.filters == {"d1": [2]}
    assert "avon" not in reading.masked
    assert "Savon parfumé" in answer(cube, reading)["basis"]
    # Deux savons : le code ne choisit pas à la place du lecteur.
    towns[1]["label"] = "Savon noir"
    assert not read_question(cube, "Montant du savon en janvier").sure
