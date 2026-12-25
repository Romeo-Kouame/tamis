"""Répond à une question posée sur un résultat : « quelle ville vend le plus ? ».

Le code lit la question, choisit la mesure et le regroupement, puis calcule sur le cube. Quand les
mots ne suffisent pas, l'appelant peut demander à une IA de choisir, jamais de calculer :
`Reading.masked` est la question sans les catégories du fichier.
"""

import datetime as dt
import re
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from typing import Any

from tamis_engine.columns import plain_name
from tamis_engine.filters import aggregate, shown
from tamis_engine.wording import AVERAGED, MONTHS, NBSP, RESULT, number, period_name

TIME = "period"
ORDERS = ("max", "min", "all", "total")
SMALL = 10  # sous ce nombre de lignes, un classement est fragile
ROWS: dict[str, Any] = {
    "id": "rows", "label": "Nombre de lignes", "role": "sum", "unit": None, "value": None
}  # fmt: skip

_PLAIN_MONTHS = [plain_name(month) for month in MONTHS]
_SALES = re.compile(
    r"\b(vend(re|ent|ons|ez|ait|us?|ues?)?|ventes?|chiffre d.affaires|ca|rapport(e|ent|er|ait)"
    r"|revenus?|recettes?)\b"
)
_SALES_LABEL = re.compile(
    r"montant|vente|sales|chiffre|\bca\b|revenu|revenue|recette|total|amount"
)  # fmt: skip
_PROFIT = re.compile(
    r"\b(rentab\w+|benefices?|profits?|gagn\w+|perd\w*|pertes?|deficit\w*|marges?)\b"
)
_LOSS = re.compile(r"\b(perd\w*|pertes?|deficit\w*)\b")
_PRICE = re.compile(r"\b(cher|chers|chere|cheres|couteu\w+)\b")
_COUNT = re.compile(r"\b(combien de|nombre de|effectifs?) (lignes?|ventes?|enregistrements?)\b")
_MAX = re.compile(
    r"\b(plus (?!bas|faible|petit)|meilleur\w*|premiere?s?|maximum|max|record|en tete|top)"
)
_MIN = re.compile(
    r"\b(moins|pires?|derniere?s?|minimum|min|plus (bas|basse|faible|petit|petite)s?)\b"
)
_ALL = re.compile(
    r"\b(evolu\w+|tendances?|class\w+|repartit\w+|repart\w+|compar\w+|par|selon|chaque|chacune?)\b"
)
_TOTAL = re.compile(r"\b(combien|totale?|totaux|somme|moyen(ne)?s?|quelle? est)\b")
_WHEN = re.compile(
    r"\b(evolu\w+|tendances?|quand|mois|periodes?|semaines?|jours?|annees?|trimestres?|saisons?)\b"
)
_LAST = re.compile(r"\b(dernier mois|mois dernier|derniere semaine|semaine derniere)\b")
_QUARTER = re.compile(
    r"\b(?:t([1-4])|(premier|1er|deuxieme|2e|troisieme|3e|quatrieme|4e|dernier)"
    r" (trimestre|semestre))\b"
)
_RANKS = {
    "premier": 0, "1er": 0, "deuxieme": 1, "2e": 1, "troisieme": 2, "3e": 2, "quatrieme": 3,
    "4e": 3,
}  # fmt: skip
_YEAR = re.compile(r"\b(?:19|20)\d\d\b")
# Ce que le tableau de bord ne sait pas dire. Le motif est donné au lieu d'un chiffre à côté.
_REFUSED = (
    (
        re.compile(r"\b(pourquoi|cause\w*|raisons?|expliqu\w+)\b"),
        "Tamis calcule des chiffres, il ne connaît pas les causes. Les décisions donnent des pistes"
        " à vérifier.",
    ),
    (
        re.compile(r"\b(prevo\w+|previsions?|predi\w+|futurs?|prochaine?s?|sera|seront|vont)\b"),
        "Tamis ne prédit pas l'avenir : il décrit ce que contient le fichier.",
    ),
    (
        re.compile(r"\b(arreter|dois|devrais|faut|conseil\w*|recommand\w+|ameliorer)\b"),
        "Pour savoir quoi faire, lisez les décisions : chacune donne sa preuve et sa confiance.",
    ),
)
_KNOWN = {
    "quel", "quels", "quelle", "quelles", "est", "sont", "ete", "etait", "les", "des", "une", "un",
    "le", "la", "de", "du", "et", "en", "au", "aux", "ce", "ces", "cette", "qui", "que", "quoi",
    "avec", "dans", "pour", "sur", "il", "elle", "on", "nous", "vous", "je", "mes", "mon", "ma",
    "nos", "notre", "vos", "votre", "ai", "ont", "avons", "avez", "fait", "font", "faire", "plus",
    "tout", "toute", "tous", "toutes", "bien", "se", "sa", "son", "ses", "leur", "leurs", "a", "l",
    "d", "s", "y", "t", "m", "n", "c", "qu", "j", "ou", "entre", "depuis", "jusqu", "avant",
    "apres", "pendant", "debut", "fin", "moi", "montre", "montrer", "donne", "donner", "affiche",
    "dis", "savoir", "veux", "voudrais", "valeur", "valeurs", "chiffre", "chiffres", "part",
    "taux", "pourcentage", "fort", "forte", "haut", "haute", "eleve", "elevee", "grand", "grande",
    "gros", "grosse", "important", "importante", "beaucoup", "argent", "comment", "cours", "sortie",
    "produit", "produisent", "s'il", "plait", "arrive", "arrivent", "obtenu", "obtient", "realise",
    "passe", "faible", "bas", "basse", "petit", "petite", "bonjour", "merci", "svp", "stp",
    "global", "general", "periode", "ligne", "lignes", "si", "ne", "me", "te", "ni", "es", "eu",
    "va", "ca", "ok",
}  # fmt: skip


class Unanswered(Exception):
    """La question est comprise, mais ce résultat ne permet pas d'y répondre."""


@dataclass(frozen=True)
class Reading:
    """Ce que le code a compris seul."""

    masked: str
    measure: str | None = None
    by: str | None = None
    order: str | None = None
    filters: dict[str, list[int]] = field(default_factory=dict)
    between: tuple[int, int] | None = None
    unknown: tuple[str, ...] = ()  # mots dont le code n'a rien fait

    @property
    def sure(self) -> bool:
        ranked = self.order in ("max", "min")
        return self.measure is not None and not self.unknown and not (ranked and not self.by)


def measures_of(cube: dict[str, Any]) -> list[dict[str, Any]]:
    return [ROWS, *cube["measures"]]


def _stem(word: str) -> str:
    return re.sub(r"(s|x|es)$", "", word)[:8] if len(word) > 3 else word


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text)


def _named(label: str, stems: set[str]) -> bool:
    """Tous les mots utiles du nom de colonne sont dans la question."""
    wanted = {_stem(w) for w in _tokens(plain_name(label)) if len(w) > 2}
    return bool(wanted) and wanted <= stems


def read_question(cube: dict[str, Any], question: str) -> Reading:
    """Lève Unanswered si la question sort de ce que le résultat peut dire."""
    text = " " + plain_name(question.replace("’", "'").replace("-", " ")) + " "
    masked = question
    for pattern, reason in _REFUSED:
        if pattern.search(text):
            raise Unanswered(reason)
    text, between = _period(cube, text)
    if re.search(r"\d", _without_values(cube, text)):
        raise Unanswered("Tamis ne filtre pas encore sur un seuil chiffré. Reformulez sans nombre.")

    # Les catégories citées deviennent des filtres et quittent la question.
    filters: dict[str, list[int]] = {}
    rate = None
    for d, i, name in _values(cube):
        found = _whole(name)
        if not found.search(text):
            continue
        # « A » est une note ou un verbe : seule la majuscule, en cours de phrase, les distingue.
        if plain_name(name) in _KNOWN and not _written(name, question):
            continue
        text = re.sub(rf"\b{re.escape(plain_name(d['label']))} +{found.pattern}", " ", text)
        text = found.sub(" ", text)
        masked = _mask(masked, name, d["label"])
        same = [m for m in cube["measures"] if m["value"] == name and m["label"] == d["label"]]
        if same and rate is None:
            rate = (same[0]["id"], d["id"], i)
        else:
            filters.setdefault(d["id"], []).append(i)

    # « savon » suffit pour « Savon parfumé », si aucune autre catégorie ne contient ce mot.
    for word in _leftover(cube, text):
        if found_one := _part(cube, word):
            d, i = found_one
            filters.setdefault(d["id"], []).append(i)
            text = re.sub(rf"\b{word}\b", " ", text)
            masked = _mask(masked, word, d["label"])

    stems = {_stem(w) for w in _tokens(text)}
    measure = _measure(cube, text, stems)
    if rate and measure is None:
        measure = rate[0]  # « la part en retard » : une mesure, pas un filtre
    elif rate:
        filters.setdefault(rate[1], []).append(rate[2])
    by = _dimension(cube, text, stems, measure)
    if by is None:
        by = next((d for d, kept in filters.items() if len(kept) > 1), None)
    if by is None and _WHEN.search(text) and cube["periods"]:
        by = TIME
    order = _order(text, by)
    if measure is None and _COUNT.search(text):
        measure = "rows"
    if by == TIME and between and between[0] == between[1]:
        by, order = None, "total"
    return Reading(
        masked=masked, measure=measure, by=by, order=order, filters=filters, between=between,
        unknown=_leftover(cube, text),
    )  # fmt: skip


def _dimension(cube: dict[str, Any], text: str, stems: set[str], measure: str | None) -> str | None:
    """La première colonne citée. Une part ne se range pas selon sa propre colonne."""
    counted = next((m["label"] for m in cube["measures"]
                    if m["id"] == measure and m["role"] == "rate"), None)  # fmt: skip
    named = [d for d in cube["dimensions"] if d["label"] != counted and _named(d["label"], stems)]
    words = [_stem(w) for w in _tokens(text)]

    def place(d: dict[str, Any]) -> int:
        parts = {_stem(w) for w in _tokens(plain_name(d["label"])) if len(w) > 2}
        return next(i for i, word in enumerate(words) if word in parts)

    return str(min(named, key=place)["id"]) if named else None


def _part(cube: dict[str, Any], word: str) -> tuple[dict[str, Any], int] | None:
    if len(word) < 4:
        return None
    found = [
        (d, i)
        for d, i, name in _values(cube)
        if _stem(word) in {_stem(w) for w in _tokens(plain_name(name[:200]))}
    ]
    return found[0] if len(found) == 1 else None


def _whole(name: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![a-z0-9]){re.escape(plain_name(name))}(?![a-z0-9])")


def _written(name: str, question: str) -> bool:
    exact = re.search(rf"(?<=\s){re.escape(name)}(?!\w)", question)
    return name != name.lower() and question != question.upper() and exact is not None


def _values(cube: dict[str, Any]) -> list[tuple[dict[str, Any], int, str]]:
    """Les plus longues d'abord : « Riz 25 kg » avant « Riz »."""
    found = [
        (d, i, value["label"])
        for d in cube["dimensions"]
        for i, value in enumerate(d["values"][: len(d["values"]) - bool(d["others"])])
        if plain_name(value["label"])
    ]
    return sorted(found, key=lambda v: -len(v[2]))


def _without_values(cube: dict[str, Any], text: str) -> str:
    columns = [x["label"] for x in [*cube["measures"], *cube["dimensions"]]]
    for name in [*(name for _, _, name in _values(cube)), *columns]:
        text = _whole(name).sub(" ", text)
    return text


def _mask(question: str, name: str, column: str) -> str:
    """Remplace le nom, quels que soient ses accents et sa casse."""
    pattern = rf"(?<![a-z0-9]){re.escape(_same_length(name))}(?![a-z0-9])"
    places = [m.start() for m in re.finditer(pattern, _same_length(question))]
    for at in reversed(places):
        question = f"{question[:at]}[une valeur de {column}]{question[at + len(name) :]}"
    return question if places else ""  # écrit autrement : la question ne partira pas


def _same_length(text: str) -> str:
    out = []
    for character in text:
        plain = plain_name(character)
        out.append(plain if len(plain) == 1 else " ")
    return "".join(out)


def _measure(cube: dict[str, Any], text: str, stems: set[str]) -> str | None:
    measures = cube["measures"]
    if _COUNT.search(text):
        return "rows"
    named = [m for m in measures if m["role"] != "rate" and _named(m["label"], stems)]
    if named:
        return str(max(named, key=lambda m: len(m["label"]))["id"])
    for words, labels in ((_PROFIT, RESULT), (_PRICE, re.compile(r"prix|price|cout|tarif"))):
        if words.search(text):
            return next((m["id"] for m in measures if labels.search(plain_name(m["label"]))), None)
    if _SALES.search(text):
        for m in measures:
            label = plain_name(m["label"])
            if m["role"] == "sum" and _SALES_LABEL.search(label) and not AVERAGED.search(label):
                return str(m["id"])
    return None


def _order(text: str, by: str | None) -> str | None:
    if _LOSS.search(text):
        return "min" if by else "total"
    if _MIN.search(text):
        return "min"
    if _MAX.search(text):
        return "max"
    if by or _ALL.search(text):
        return "all"
    return "total" if _TOTAL.search(text) else None


def _leftover(cube: dict[str, Any], text: str) -> tuple[str, ...]:
    known = set(_KNOWN)
    for label in (x["label"] for x in [*cube["measures"], *cube["dimensions"]]):
        known |= {_stem(w) for w in _tokens(plain_name(label))}
    for pattern in (
        _SALES, _PROFIT, _LOSS, _PRICE, _COUNT, _MAX, _MIN, _ALL, _TOTAL, _WHEN,
    ):  # fmt: skip
        text = pattern.sub(" ", text)
    words = (w for w in _tokens(text) if len(w) > 1)
    return tuple(dict.fromkeys(w for w in words if w not in known and _stem(w) not in known))


def _period(cube: dict[str, Any], text: str) -> tuple[str, tuple[int, int] | None]:
    """Mois, années et trimestres cités, retirés du texte."""
    starts = [dt.date.fromisoformat(p) for p in cube["periods"]]
    named = [i for i, month in enumerate(_PLAIN_MONTHS, 1) if re.search(rf"\b{month}\b", text)]
    named.sort(key=lambda i: text.index(_PLAIN_MONTHS[i - 1]))
    years = [int(y) for y in _YEAR.findall(_without_values(cube, text))]
    part, last = _QUARTER.search(text), _LAST.search(text)
    if not (named or years or part or last):
        return text, None
    if not starts:
        raise Unanswered("Ce fichier n'a pas de date utilisable : Tamis ne peut pas isoler une"
                         " période.")  # fmt: skip
    if last:
        return _LAST.sub(" ", text), (len(starts) - 1, len(starts) - 1)
    if part:
        size = 6 if part[3] == "semestre" else 3
        rank = int(part[1]) - 1 if part[1] else _RANKS.get(part[2], 12 // size - 1)
        named = [rank * size + 1, (rank + 1) * size]
        text = _QUARTER.sub(" ", text)
    year = years[-1] if years else starts[-1].year
    if named and not years:  # le plus récent des mois cités
        known = [s.year for s in starts if s.month in named]
        year = max(known, default=year)
    first_year = years[0] if len(years) > 1 else year
    if named:
        low, high = dt.date(first_year, named[0], 1), dt.date(year, named[-1], 1)
        if low > high:
            low, high = (high, low) if len(years) > 1 else (dt.date(year - 1, low.month, 1), high)
    else:
        low, high = dt.date(first_year, 1, 1), dt.date(year, 12, 1)
    if re.search(r"\b(depuis|a partir)\b", text):
        high = starts[-1]
    elif re.search(r"\bjusqu", text):
        low = starts[0]
    elif re.search(r"\bavant\b", text):
        low, high = starts[0], low - dt.timedelta(days=1)
    elif re.search(r"\bapres\b", text):
        low, high = (high.replace(day=28) + dt.timedelta(days=4)).replace(day=1), starts[-1]
    months = [(s.year, s.month) for s in starts]
    if cube["period"] == "year":
        if named:
            raise Unanswered("Ce résultat est rangé par année : Tamis ne peut pas isoler un mois.")
        months = [(s.year, 1) for s in starts]
    kept = [
        i for i, m in enumerate(months) if (low.year, low.month) <= m <= (high.year, high.month)
    ]
    if not kept:
        raise Unanswered(
            f"Cette période n'est pas dans le fichier : il va de {_date(cube, 0)} à"
            f" {_date(cube, len(starts) - 1)}."
        )
    for word in (*_PLAIN_MONTHS, r"(?:19|20)\d\d", "depuis", "avant", "apres"):
        text = re.sub(rf"\b{word}\b", " ", text)
    return text, (kept[0], kept[-1])


def _date(cube: dict[str, Any], i: int) -> str:
    return period_name(dt.date.fromisoformat(cube["periods"][i]), cube["period"])


# --- Réponse ---


def value_text(measure: dict[str, Any], value: float) -> str:
    if measure["role"] == "rate":
        return number(round(value * 100, 1)) + NBSP + "%"
    return number(value, measure["unit"])


def _subject(measure: dict[str, Any]) -> str:
    if measure["id"] == "rows":
        return "Nombre de lignes"
    if measure["role"] == "rate":
        return f"Part « {measure['value'] or 'Oui'} » dans « {measure['label']} »"
    return f"« {measure['label']} »" + (" en moyenne" if measure["role"] == "mean" else "")


def _join(parts: Iterable[str]) -> str:
    *rest, last = parts
    return f"{', '.join(rest)} et {last}" if rest else last


def answer(cube: dict[str, Any], reading: Reading) -> dict[str, Any]:
    """Le calcul et sa phrase. Tous les nombres viennent du cube."""
    assert reading.measure is not None  # noqa: S101
    measure = next(m for m in measures_of(cube) if m["id"] == reading.measure)
    by = None if reading.order == "total" else reading.by
    order = reading.order if by and reading.order in ORDERS else "all" if by else "total"
    groups = aggregate(
        cube, measure["id"], "t" if by == TIME else by,
        {d: set(kept) for d, kept in reading.filters.items()}, reading.between,
    )  # fmt: skip
    rows = sum(group[0] for group in groups.values())
    if not rows:
        raise Unanswered("Aucune ligne du fichier ne correspond à cette question.")
    dimension = next((d for d in cube["dimensions"] if d["id"] == by), None)
    labels = [v["label"] for v in dimension["values"]] if dimension else []
    if by == TIME:
        labels = [_date(cube, i) for i in range(len(cube["periods"]))]
    if dimension and dimension["others"]:
        labels = labels[:-1]
    items: list[dict[str, Any]] = []
    aside = 0  # cases vides et valeurs regroupées
    for place, group in sorted(groups.items(), key=lambda g: (g[0] is None, g[0] or 0)):
        value = shown(measure["role"], group)
        if by and (place is None or place >= len(labels)):
            aside += group[0]
        elif value is not None:
            label = labels[place] if place is not None else None
            items.append({"place": place, "label": label, "rows": group[0], "value": value})
    if not items:
        raise Unanswered(f"La colonne « {measure['label']} » est vide pour cette sélection.")
    notes = []
    if by != TIME and by:
        items.sort(key=lambda x: x["value"], reverse=order != "min")
    if aside:
        notes.append(
            f"{number(aside)} lignes sans valeur, ou regroupées dans « Autres », ne sont pas"
            " classées."
        )
    text, ranked = _sentence(cube, measure, by, order, items)
    if order in ("max", "min") and ranked["rows"] < SMALL:
        notes.append(f"« {ranked['label']} » ne compte que {number(ranked['rows'])} lignes : à"
                     " vérifier.")  # fmt: skip
    return {
        "answer": text,
        "basis": f"Calculé sur {number(rows)} lignes{_scope(cube, reading)}.",
        "measure": measure["id"], "by": by, "order": order,
        "filters": reading.filters, "between": reading.between,
        "items": items, "notes": notes,
    }  # fmt: skip


def _sentence(
    cube: dict[str, Any], measure: dict[str, Any], by: str | None, order: str,
    items: list[dict[str, Any]],
) -> tuple[str, dict[str, Any]]:  # fmt: skip
    subject = _subject(measure)

    def said(x: dict[str, Any]) -> str:
        return value_text(measure, x["value"])

    if by is None:
        if measure["id"] == "rows":
            return f"Il y a {said(items[0])} lignes.", items[0]
        total = " au total" if measure["role"] == "sum" else ""
        return f"{subject}{total} : {said(items[0])}.", items[0]
    if by == TIME:
        first, last = items[0], items[-1]
        if order == "all":
            if first is last:
                return f"{subject} : {said(first)}, pour une seule période.", first
            change = ""
            if measure["role"] != "rate" and first["value"] > 0:
                percent = round((last["value"] / first["value"] - 1) * 100)
                change = f", soit {'+' if percent > 0 else ''}{number(percent)}{NBSP}%"
            high = max(items, key=lambda x: x["value"])
            return (
                f"{subject} passe de {said(first)} ({first['label']}) à {said(last)}"
                f" ({last['label']}){change}. Le plus haut : {high['label']}, avec {said(high)}."
            ), last
        choose = max if order == "max" else min
        pick = choose(items, key=lambda x: x["value"])
        side = "haut" if order == "max" else "bas"
        return f"{subject} : le plus {side} est {pick['label']}, avec {said(pick)}.", pick
    top = items[0]
    if order == "all":
        rest = len(items) - 3
        listed = _join(f"{x['label']} ({said(x)})" for x in items[:3])
        more = f" Les {rest} autres suivent." if rest > 1 else ""
        return f"{subject}, du plus haut au plus bas : {listed}.{more}", top
    equal = [x for x in items if x["value"] == top["value"]]
    side = "haut" if order == "max" else "bas"
    if len(equal) > 1:
        names = _join(str(x["label"]) for x in equal[:4])
        return f"{subject} : {names} sont à égalité au plus {side}, avec {said(top)}.", top
    share = ""
    if order == "max" and measure["role"] == "sum" and all(x["value"] >= 0 for x in items):
        whole = sum(x["value"] for x in items)
        if whole and len(items) > 1:
            share = f", soit {number(round(top['value'] / whole * 100, 1))}{NBSP}% du total"
    following = _join(f"{x['label']} ({said(x)})" for x in items[1:3]) if len(items) > 1 else ""
    then = f" Viennent ensuite {following}." if len(items) > 2 else (
        f" Vient ensuite {following}." if following else "")  # fmt: skip
    where = "en tête" if order == "max" else "en dernier"
    return f"{subject} : {top['label']} arrive {where}, avec {said(top)}{share}.{then}", top


def _scope(cube: dict[str, Any], reading: Reading) -> str:
    dimensions = {d["id"]: d for d in cube["dimensions"]}
    parts = []
    for id_, kept in reading.filters.items():
        names = _join(dimensions[id_]["values"][i]["label"] for i in kept)
        parts.append(f", {dimensions[id_]['label']} : {names}")
    if cube["periods"]:
        first, last = reading.between or (0, len(cube["periods"]) - 1)
        parts.append(
            f", {_date(cube, first)}" if first == last
            else f", de {_date(cube, first)} à {_date(cube, last)}"
        )  # fmt: skip
    return "".join(parts)


def chosen(reading: Reading, measure: str, by: str | None, order: str) -> Reading:
    """Le choix d'une IA complète la lecture du code. Filtres et période restent ceux du code."""
    if order in ("max", "min") and by is None:
        order = "total"
    return replace(reading, measure=measure, by=by, order=order, unknown=())


def suggestions(cube: dict[str, Any]) -> list[str]:
    """Des questions auxquelles le code répond seul."""
    measures, dimensions = cube["measures"], cube["dimensions"]
    numbers = [m for m in measures if m["role"] != "rate"]
    main = numbers[0]["label"] if numbers else None
    asked = []
    if main and dimensions:
        asked.append(f"{dimensions[0]['label']} : le plus fort « {main} » ?")
        asked.append(f"{dimensions[-1]['label']} : le plus faible « {main} » ?")
    if main and len(cube["periods"]) > 1:
        asked.append(f"Comment évolue « {main} » ?")
    if len(numbers) > 1 and dimensions:
        asked.append(f"« {numbers[-1]['label']} » par « {dimensions[0]['label']} » ?")
    return asked or ["Combien de lignes ?"]
