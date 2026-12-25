"""Compare deux résultats : ce mois-ci contre le mois dernier, une année contre une autre.

Rien n'est relu dans les fichiers : tout vient des deux cubes. Une colonne n'est comparée que si
elle porte le même nom, le même rôle et la même unité des deux côtés.
"""

import datetime as dt
from typing import Any

from tamis_engine.ask import ROWS, value_text
from tamis_engine.columns import plain_name
from tamis_engine.filters import aggregate, shown
from tamis_engine.wording import NBSP, number, period_name

DAYS = {"day": 1, "week": 7, "month": 30.4, "quarter": 91.3, "year": 365.25}
SMALL = 30


def compare(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    pairs = _pairs(before["measures"], after["measures"], ("role", "value", "unit"))
    pairs = [(ROWS, ROWS), *pairs]
    axes = _pairs(before["dimensions"], after["dimensions"], ())
    # Les totaux ne se comparent tels quels que sur la même durée.
    lengths = [_length(cube) for cube in (before, after)]
    uneven = None not in lengths and _far(*lengths)
    each = uneven and before["period"] == after["period"]
    measures = [_measure(before, after, a, b, each) for a, b in pairs]
    return {
        "before": _covered(before),
        "after": _covered(after),
        "period": before["period"] if each else None,
        "measures": measures,
        "dimensions": [
            {
                "label": b["label"],
                "values": _names(a, b),
                "cells": [_cells(before, after, m, axis=(a, b)) for m in pairs],
            }
            for a, b in axes
        ],
        "only_before": _alone(before, pairs, axes, 0),
        "only_after": _alone(after, pairs, axes, 1),
        "warnings": _warnings(before, after, measures, uneven, each),
        "summary": _summary(before, after, pairs, axes, measures),
    }


def _pairs(
    left: list[dict[str, Any]], right: list[dict[str, Any]], same: tuple[str, ...]
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    def key(x: dict[str, Any]) -> tuple[Any, ...]:
        return (plain_name(x["label"]), *(x[name] for name in same))

    known = {key(x): x for x in left}
    return [(known[key(x)], x) for x in right if key(x) in known]


def _covered(cube: dict[str, Any]) -> dict[str, Any]:
    if not cube["periods"]:
        return {"start": None, "end": None}
    names = [
        period_name(dt.date.fromisoformat(cube["periods"][i]), cube["period"]) for i in (0, -1)
    ]
    return {"start": names[0], "end": names[1]}


def _length(cube: dict[str, Any]) -> float | None:
    return len(cube["periods"]) * DAYS[cube["period"]] if cube["periods"] else None


def _far(a: float | None, b: float | None) -> bool:
    return bool(a and b) and max(a or 0, b or 0) / min(a or 1, b or 1) > 1.15


def _change(role: str, old: float | None, new: float | None) -> float | None:
    """En points pour une part, en pourcentage sinon. Sans base positive, aucun pourcentage."""
    if old is None or new is None:
        return None
    if role == "rate":
        return round((new - old) * 100, 1)
    return round((new / old - 1) * 100, 1) if old > 0 else None


def _measure(
    before: dict[str, Any], after: dict[str, Any], a: dict[str, Any], b: dict[str, Any], each: bool
) -> dict[str, Any]:
    old, new = (
        aggregate(cube, m["id"]).get(None, (0, 0.0, 0)) for cube, m in ((before, a), (after, b))
    )
    role = b["role"]
    values = shown(role, old), shown(role, new)
    found = {
        "label": b["label"], "role": role, "unit": b["unit"], "value": b["value"],
        "before": values[0], "after": values[1], "change": _change(role, *values),
        "per_period": None,
    }  # fmt: skip
    if each and role == "sum" and None not in values:
        usual = [
            (v or 0) / len(cube["periods"])
            for v, cube in zip(values, (before, after), strict=True)
        ]  # fmt: skip
        found["per_period"] = {
            "before": usual[0], "after": usual[1], "change": _change(role, *usual)
        }  # fmt: skip
    return found


def _kept(d: dict[str, Any]) -> list[str]:
    labels = [v["label"] for v in d["values"]]
    return labels[:-1] if d["others"] else labels


def _names(a: dict[str, Any], b: dict[str, Any]) -> list[dict[str, Any]]:
    """« absent » seulement si l'autre fichier montre toutes ses valeurs."""
    old = {plain_name(name): name for name in _kept(a)}
    new = {plain_name(name): name for name in _kept(b)}
    found = []
    for key in dict.fromkeys([*new, *old]):
        state = "both"
        if key not in old:
            state = "hidden_before" if a["others"] else "new"
        elif key not in new:
            state = "hidden_after" if b["others"] else "gone"
        found.append({"label": new.get(key) or old[key], "state": state})
    return found


def _cells(
    before: dict[str, Any], after: dict[str, Any], pair: tuple[dict[str, Any], dict[str, Any]],
    axis: tuple[dict[str, Any], dict[str, Any]],
) -> list[list[float | None]]:  # fmt: skip
    """[avant, après] pour chaque valeur de _names, dans le même ordre."""
    sides = []
    for cube, measure, d in zip((before, after), pair, axis, strict=True):
        groups = aggregate(cube, measure["id"], d["id"])
        labels = _kept(d)
        sides.append(
            {
                plain_name(labels[place]): shown(measure["role"], group)
                for place, group in groups.items()
                if place is not None and place < len(labels)
            }
        )
    return [[side.get(plain_name(x["label"])) for side in sides] for x in _names(*axis)]


def _alone(cube: dict[str, Any], pairs: Any, axes: Any, side: int) -> list[str]:
    used = {pair[side]["id"] for pair in [*pairs, *axes]}
    columns = [*cube["measures"], *cube["dimensions"]]
    return list(dict.fromkeys(x["label"] for x in columns if x["id"] not in used))


def _warnings(
    before: dict[str, Any], after: dict[str, Any], measures: list[dict[str, Any]],
    uneven: bool, each: bool,
) -> list[str]:  # fmt: skip
    found = []
    if len(measures) == 1:
        found.append("Aucune colonne de nombres commune : seul le nombre de lignes est comparé.")
    if uneven:
        found.append(
            "Les deux fichiers ne couvrent pas la même durée. Comparez les moyennes et les parts"
            + (", ou les totaux ramenés à une période." if each else ", pas les totaux.")
        )
    if not before["periods"] or not after["periods"]:
        found.append("Un des fichiers n'a pas de date : Tamis ne peut pas vérifier les durées.")
    elif set(before["periods"]) & set(after["periods"]) and before["period"] == after["period"]:
        found.append(
            "Les deux fichiers se recouvrent : des lignes peuvent être comptées deux fois."
        )
    elif before["periods"][0] > after["periods"][0]:
        found.append("La référence est plus récente que l'autre fichier. Inversez-les si besoin.")
    if min(measures[0]["before"] or 0, measures[0]["after"] or 0) < SMALL:
        found.append(f"Moins de {SMALL} lignes d'un côté : un écart peut venir du hasard.")
    return found


def _summary(
    before: dict[str, Any], after: dict[str, Any], pairs: Any, axes: Any,
    measures: list[dict[str, Any]],
) -> list[str]:  # fmt: skip
    """Le total principal, puis ce qui l'a le plus fait bouger."""
    main = next((i for i, m in enumerate(measures) if i and m["role"] == "sum"), 0)
    found = measures[main]
    if found["before"] is None or found["after"] is None:
        return []

    def said(value: float) -> str:
        return value_text(pairs[main][1], value)

    change = found["change"]
    name = "Nombre de lignes" if not main else f"« {found['label']} »"
    percent = "" if change is None else f" ({_signed(change)}{NBSP}%)"
    lines = [f"{name} passe de {said(found['before'])} à {said(found['after'])}{percent}."]
    if axes:
        cells = _cells(before, after, pairs[main], axes[0])
        gaps = [
            ((new or 0) - (old or 0), x["label"])
            for x, (old, new) in zip(_names(*axes[0]), cells, strict=True)
            if not x["state"].startswith("hidden")
        ]
        for pick, verb in ((max, "progresse"), (min, "recule")):
            gap, label = pick(gaps, default=(0, ""))
            if (gap > 0) if pick is max else (gap < 0):
                lines.append(f"« {label} » {verb} le plus : {_signed_text(said(gap), gap)}.")
    return lines


def _signed(value: float) -> str:
    return ("+" if value > 0 else "") + number(value)


def _signed_text(text: str, value: float) -> str:
    return f"+{text}" if value > 0 else text
