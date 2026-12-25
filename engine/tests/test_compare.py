"""Deux résultats côte à côte : seules les colonnes communes, et les pièges annoncés."""

import copy
from typing import Any

import pytest
from tamis_engine.compare import compare


def cube(periods: list[str], cities: list[str], amounts: list[float]) -> dict[str, Any]:
    """Une case par période et par ville."""
    size = len(periods) * len(cities)
    return {
        "version": 1, "period": "month", "time_label": "Date", "periods": periods,
        "dimensions": [{"id": "d1", "label": "Ville", "empty": 0, "others": 0,
                        "values": [{"label": c} for c in cities]}],
        "measures": [
            {"id": "m2", "label": "Montant", "role": "sum", "unit": "fcfa", "value": None},
            {"id": "r3_0", "label": "Retard", "role": "rate", "unit": "%", "value": "Oui"},
        ],
        "cells": {
            "t": [t for t in range(len(periods)) for _ in cities],
            "d": [list(range(len(cities))) * len(periods)],
            "n": [20] * size,
            "m": [{"sum": amounts, "count": [20] * size},
                  {"sum": [5.0] * size, "count": [20] * size}],
        },
    }  # fmt: skip


@pytest.fixture
def before() -> dict[str, Any]:
    return cube(["2025-01-01"], ["Abidjan", "Bouaké"], [100.0, 200.0])


@pytest.fixture
def after() -> dict[str, Any]:
    found = cube(["2025-02-01"], ["bouake", "Korhogo"], [150.0, 300.0])
    found["dimensions"][0]["id"] = "d7"  # la place des colonnes peut changer
    return found


def test_values_are_matched_by_name(before: dict[str, Any], after: dict[str, Any]) -> None:
    found = compare(before, after)
    rows, amount, late = found["measures"]
    assert (rows["before"], rows["after"], rows["change"]) == (40, 40, 0)
    assert (amount["before"], amount["after"], amount["change"]) == (300, 450, 50)
    assert (late["change"], amount["per_period"]) == (0, None)
    [cities] = found["dimensions"]
    assert [(v["label"], v["state"]) for v in cities["values"]] == [
        ("bouake", "both"), ("Korhogo", "new"), ("Abidjan", "gone"),
    ]  # fmt: skip
    assert cities["cells"][1] == [[200, 150], [None, 300], [100, None]]
    assert found["warnings"] == []
    assert found["summary"][0].startswith("« Montant » passe de 300")
    assert "Korhogo" in found["summary"][1]
    assert "Abidjan" in found["summary"][2]


def test_a_rate_changes_in_points(before: dict[str, Any], after: dict[str, Any]) -> None:
    after["cells"]["m"][1]["sum"] = [10.0, 10.0]
    assert compare(before, after)["measures"][2]["change"] == 25


def test_a_negative_start_has_no_percentage(before: dict[str, Any], after: dict[str, Any]) -> None:
    before["cells"]["m"][0]["sum"] = [-500.0, 100.0]
    found = compare(before, after)
    assert found["measures"][1]["change"] is None
    assert "%" not in found["summary"][0]


def test_uneven_lengths(before: dict[str, Any]) -> None:
    longer = cube(["2025-03-01", "2025-04-01"], ["Abidjan", "Bouaké"], [100.0] * 4)
    found = compare(before, longer)
    assert "même durée" in found["warnings"][0]
    assert found["measures"][1]["per_period"] == {
        "before": 300, "after": 200, "change": pytest.approx(-33.3)
    }  # fmt: skip


def test_overlap_and_order(before: dict[str, Any], after: dict[str, Any]) -> None:
    assert any("se recouvrent" in w for w in compare(before, copy.deepcopy(before))["warnings"])
    assert any("plus récente" in w for w in compare(after, before)["warnings"])


def test_nothing_in_common(before: dict[str, Any], after: dict[str, Any]) -> None:
    after["dimensions"][0]["label"] = "Commune"
    for measure in after["measures"]:
        measure["unit"] = "eur"
    after["periods"], after["cells"]["t"] = [], [None, None]
    found = compare(before, after)
    assert [m["label"] for m in found["measures"]] == ["Nombre de lignes"]
    assert found["dimensions"] == []
    assert found["only_before"] == ["Montant", "Retard", "Ville"]
    assert found["only_after"] == ["Montant", "Retard", "Commune"]
    assert len(found["warnings"]) == 2


def test_a_hidden_value_is_not_called_new(before: dict[str, Any], after: dict[str, Any]) -> None:
    before["dimensions"][0]["values"].append({"label": "Autres (3)"})
    before["dimensions"][0]["others"] = 3
    states = {v["label"]: v["state"] for v in compare(before, after)["dimensions"][0]["values"]}
    assert states == {"bouake": "both", "Korhogo": "hidden_before", "Abidjan": "gone"}
