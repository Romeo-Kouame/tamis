"""Suivi d'une décision : le même chiffre, mesuré dans un fichier plus récent.

Au départ, on retient la moyenne du groupe visé et celle du reste. Plus tard, on refait la mesure
sur les seules lignes d'après la décision, puis on demande si l'écart se distingue du hasard, et
si le reste du fichier n'a pas bougé autant. Un chiffre qui bouge n'est jamais présenté comme une
preuve que la décision a marché.
"""

import datetime as dt
from math import sqrt
from typing import Any

from tamis_engine.analysis import MIN_GROUP, SIGNIFICANT, Role
from tamis_engine.ask import value_text
from tamis_engine.columns import plain_name
from tamis_engine.stats import Group, merge, t_p_value, welch
from tamis_engine.wording import BAD, GOOD, NBSP, number

SMALL_EFFECT = 0.2  # comme pour les constats : en dessous, l'écart est minime
CAUTION = (
    "Ce n'est pas une preuve : une saison, un prix ou un autre changement peut aussi l'expliquer."
)


def _groups(
    tracks: dict[str, Any], dimension: dict[str, Any], measure: dict[str, Any], since: str | None
) -> dict[str, Group]:
    place = 3 * tracks["measures"].index(measure)
    found: dict[str, list[Group]] = {}
    for start, value, cells in dimension["cells"]:
        n, mean, var = cells[place : place + 3]
        if n and (since is None or (start is not None and start >= since)):
            name = plain_name(dimension["values"][value])
            found.setdefault(name, []).append(Group(n, mean, var or 0.0))
    return {name: merge(groups) for name, groups in found.items()}


def _kept(group: Group | None) -> dict[str, float] | None:
    return {"n": group.n, "mean": group.mean, "var": group.var} if group else None


def baseline(tracks: dict[str, Any], where: dict[str, Any]) -> dict[str, Any] | None:
    """Le point de départ. None : cette décision ne vise pas un groupe, rien à suivre."""
    measure = next((m for m in tracks["measures"] if m["id"] == where["measure"]), None)
    dimension = next((d for d in tracks["dimensions"] if d["id"] == where["dimension"]), None)
    if measure is None or dimension is None or where["value"] is None:
        return None
    groups = _groups(tracks, dimension, measure, None)
    group = groups.pop(plain_name(where["value"]), None)
    if group is None or not groups:
        return None
    return {
        "measure": {key: measure[key] for key in ("label", "role", "unit", "value")},
        "dimension": dimension["label"],
        "segment": where["value"],
        "group": _kept(group),
        "rest": _kept(merge(list(groups.values()))),
        "text": value_text(measure, group.mean),
        "start": tracks["start"],
        "end": tracks["end"],
    }


def expected(target: dict[str, Any]) -> int:
    """1 si l'on espère une hausse, -1 une baisse : d'après le nom, sinon vers le reste."""
    measure = target["measure"]
    name = plain_name(f"{measure['label']} {measure['value'] or ''}")
    if BAD.search(name):
        return -1
    if GOOD.search(name):
        return 1
    return 1 if target["group"]["mean"] < target["rest"]["mean"] else -1


def check(
    target: dict[str, Any], direction: int, since: dt.date, tracks: dict[str, Any]
) -> dict[str, Any] | None:
    """La mesure dans ce fichier. None : il ne parle pas de la même chose."""
    wanted = target["measure"]
    named = [
        m for m in tracks["measures"]
        if plain_name(m["label"]) == plain_name(wanted["label"]) and m["role"] == wanted["role"]
        and m["unit"] == wanted["unit"]
    ]  # fmt: skip
    measure = next((m for m in named if _same(m["value"], wanted["value"])), None)
    dimension = next(
        (d for d in tracks["dimensions"] if _same(d["label"], target["dimension"])), None
    )
    if dimension is None or not named:
        return None
    # Des lignes du départ peuvent revenir dans un fichier qui s'allonge : elles sont écartées.
    begin = since.isoformat()
    if target["end"]:
        begin = max(begin, (dt.date.fromisoformat(target["end"]) + dt.timedelta(1)).isoformat())
    dated = tracks["end"] is not None
    if dated and not any(row[0] and row[0] >= begin for row in dimension["cells"]):
        return _told(
            "early", target, f"Ce fichier ne contient pas de période complète {_from(begin)}."
        )
    groups = _groups(tracks, dimension, measure or named[0], begin if dated else None)
    if measure is None:  # la valeur suivie a disparu du fichier : sa part est nulle partout
        groups = {name: Group(g.n, 0.0, 0.0) for name, g in groups.items()}
    group = groups.pop(plain_name(target["segment"]), None)
    rest = merge(list(groups.values())) if groups else None
    notes = [] if dated else [
        "Ce fichier n'a pas de date : Tamis ne peut pas vérifier qu'il vient après la décision."
    ]  # fmt: skip
    figures: dict[str, Any] = {
        "before": target["group"]["mean"], "after": group and group.mean,
        "rest_before": target["rest"]["mean"], "rest_after": rest and rest.mean,
        "rows": group.n if group else 0,
        "start": max(begin, tracks["start"]) if dated else None, "end": tracks["end"],
    }  # fmt: skip
    if group is None:
        text = f"« {target['segment']} » n'apparaît plus dans les lignes d'après la décision."
        if rest:
            old = merge([Group(**target[part]) for part in ("group", "rest")])
            text += f" {_subject(wanted)}, tout le fichier : {_moved(wanted, old.mean, rest.mean)}."
        return _told("gone", target, text, notes, figures)
    lines = number(group.n) + NBSP + ("ligne" if group.n == 1 else "lignes")
    text = (
        f"{_subject(wanted)}, « {target['segment']} » :"
        f" {_moved(wanted, target['group']['mean'], group.mean)}, sur {lines}."
    )
    if group.n < MIN_GROUP:
        notes.append(f"Il faut au moins {MIN_GROUP} lignes pour distinguer un effet du hasard.")
        return _told("few", target, text, notes, figures)
    old = Group(**target["group"])
    way = _way(old, group)
    if way == 0:
        return _told("stable", target, text, ["L'écart peut venir du hasard.", *notes], figures)
    if rest:
        moved = _moved(wanted, target["rest"]["mean"], rest.mean)
        shared = not _apart(old, group, Group(**target["rest"]), rest, way)
        figures["shared"] = shared
        notes.append(
            f"Le reste du fichier a bougé dans les mêmes proportions ({moved}) : votre décision"
            " n'y est sans doute pour rien."
            if shared else f"Le reste du fichier n'a pas suivi : {moved}."
        )  # fmt: skip
    state = "better" if way == direction else "worse"
    return _told(
        state, target, text, notes if figures.get("shared") else [*notes, CAUTION], figures
    )


def _same(a: str | None, b: str | None) -> bool:
    return a == b if a is None or b is None else plain_name(a) == plain_name(b)


def _way(old: Group, new: Group) -> int:
    """1 hausse, -1 baisse, 0 si l'écart est minime ou peut venir du hasard."""
    found = welch(new, old)
    if found is None:  # aucune variation d'un côté comme de l'autre
        return (new.mean > old.mean) - (new.mean < old.mean)
    if found.p >= SIGNIFICANT or abs(found.effect) < SMALL_EFFECT:
        return 0
    return 1 if found.value > 0 else -1


def _apart(old: Group, new: Group, rest_old: Group, rest_new: Group, way: int) -> bool:
    """Le groupe a-t-il bougé plus que le reste, dans le même sens ? Différence des différences."""
    more = (new.mean - old.mean) - (rest_new.mean - rest_old.mean)
    sizes = [g for g in (old, new, rest_old, rest_new) if g.n > 1]
    error = sqrt(sum(g.var / g.n for g in sizes))
    if more * way <= 0:
        return False
    return not error or t_p_value(more / error, min(g.n for g in sizes) - 1) < SIGNIFICANT


TITLES = {
    "better": "Le chiffre va dans le sens attendu",
    "worse": "Le chiffre va dans l'autre sens",
    "stable": "Pas de changement net",
    "few": "Trop peu de lignes pour conclure",
    "gone": "Ce groupe a disparu du fichier",
    "early": "Rien à mesurer pour l'instant",
    "shared": "Tout le fichier a bougé, pas seulement ce groupe",
}


def _told(
    state: str, target: dict[str, Any], text: str, notes: list[str] | None = None,
    figures: dict[str, Any] | None = None,
) -> dict[str, Any]:  # fmt: skip
    measure = target["measure"]
    empty = {
        "before": target["group"]["mean"],
        "after": None,
        "rows": 0,
        "start": None,
        "end": None,
    }
    found = {**empty, "rest_before": None, "rest_after": None, "shared": False, **(figures or {})}
    for side in ("before", "after", "rest_before", "rest_after"):
        value = found[side]
        found[f"{side}_text"] = None if value is None else value_text(measure, value)
    return {
        "state": state,
        "title": TITLES["shared" if found["shared"] else state],
        "text": text,
        "notes": notes or [],
        **found,
    }


def _from(day: str) -> str:
    return f"à partir du {dt.date.fromisoformat(day):%d/%m/%Y}"


def _subject(measure: dict[str, Any]) -> str:
    if measure["role"] == Role.RATE:
        return f"Part de « {measure['value'] or 'Oui'} »"
    return f"{measure['label']} par ligne"


def _moved(measure: dict[str, Any], old: float, new: float) -> str:
    return f"de {value_text(measure, old)} à {value_text(measure, new)}"
