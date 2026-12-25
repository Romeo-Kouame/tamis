"""Lecture filtrée du cube. Sans DuckDB : l'API peut s'en servir sans alourdir sa mémoire."""

from typing import Any


def aggregate(
    cube: dict[str, Any],
    measure: str,
    by: str | None = None,
    filters: dict[str, set[int]] | None = None,
    between: tuple[int, int] | None = None,
) -> dict[int | None, tuple[int, float, int]]:
    """Référence du calcul fait par le navigateur : clé → (lignes, somme, valeurs remplies)."""
    cells = cube["cells"]
    places = {d["id"]: j for j, d in enumerate(cube["dimensions"])}
    ids = [m["id"] for m in cube["measures"]]
    values = cells["m"][ids.index(measure)] if measure in ids else None
    keys = cells["t"] if by == "t" else cells["d"][places[by]] if by else None
    result: dict[int | None, tuple[int, float, int]] = {}
    for i, rows in enumerate(cells["n"]):
        t = cells["t"][i]
        if between and (t is None or not between[0] <= t <= between[1]):
            continue
        if any(cells["d"][places[d]][i] not in kept for d, kept in (filters or {}).items()):
            continue
        key = keys[i] if keys else None
        n, total, count = result.get(key, (0, 0.0, 0))
        if values is None:  # nombre de lignes
            result[key] = (n + rows, total + rows, count + rows)
        else:
            added = values["sum"][i], values["count"][i]
            result[key] = (n + rows, total + added[0], count + added[1])
    return result


def shown(role: str, group: tuple[int, float, int]) -> float | None:
    """Total pour ce qui s'additionne ; moyenne ou taux sinon."""
    _, total, count = group
    return total if role == "sum" else total / count if count else None
