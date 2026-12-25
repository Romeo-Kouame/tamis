"""Écriture des nombres et des dates, et indices tirés des noms de colonnes."""

import datetime as dt
import re

from tamis_engine.columns import plain_name

NBSP = "\u00a0"
MONTHS = [
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
]

ADDITIVE = re.compile(
    r"montant|quantite|\bqte\b|\bqty\b|quantity|vente|sales|total|chiffre|\bca\b|revenu|revenue"
    r"|recette|cout|cost|depense|charge|marge|profit|benefice|perte|production|volume|poids|weight"
    r"|distance|nombre|\bnb\b|count|amount|surface|budget|paye|stock|duree|heures"
)
AVERAGED = re.compile(
    r"prix|price|taux|rate|moyen|average|\bnote\b|score|\bage\b|temperature|humidite|tarif"
    r"|unitaire|indice|ratio|part\b|pourcent|percent|latitude|longitude|annee|year"
)
BAD = re.compile(
    r"cout|cost|depense|charge|perte|retard|delai|duree|annul|echec|erreur|defaut|panne|plainte"
    r"|absence|dette|impaye|retour|rembours|attente|accident|late|fail|cancel|delay|churn|refus"
)
GOOD = re.compile(
    r"montant|vente|sales|chiffre|\bca\b|revenu|revenue|recette|marge|profit|benefice|production"
    r"|rendement|quantite|\bnote\b|score|satisf|\blivre|reussi|valide|\bpaye|success|paid|amount"
)
# Ce qui reste à la fin : l'emporte sur les volumes quand deux mesures se contredisent.
RESULT = re.compile(r"marge|profit|benefice|rentab|margin")
OUTCOME = re.compile(
    r"statut|status|\betat\b|resultat|result|issue|satisf|decision|reponse|outcome|conclusion"
    r"|livraison|delivery|paiement|payment"
)
STOP_WORDS = {
    "avec", "dans", "pour", "plus", "moins", "quel", "quels", "quelle", "quelles", "comment",
    "pourquoi", "leur", "leurs", "cette", "sont", "mieux", "faire", "veux", "voudrais", "savoir",
    "comprendre", "analyser", "donnees", "notre", "votre", "entre", "les", "des", "une", "est",
}  # fmt: skip


def number(value: float, unit: str | None = None) -> str:
    size = abs(value)
    if size >= 1000 or value == int(value):
        text = f"{value:,.0f}"
    elif size >= 100:
        text = f"{value:.1f}"
    elif size >= 1:
        text = f"{value:.2f}"
    else:
        text = f"{value:.3g}" if size >= 1e-4 else f"{value:.1e}"
    if "." in text and "e" not in text:
        text = text.rstrip("0").rstrip(".")
    text = text.replace(",", NBSP).replace(".", ",").replace("-", "−")
    text = "0" if text == "−0" else text
    return text + (NBSP + unit.upper() if unit else "")


def period_name(start: dt.date, unit: str) -> str:
    match unit:
        case "year":
            return str(start.year)
        case "month":
            return f"{MONTHS[start.month - 1]} {start.year}"
        case "week":
            return f"semaine du {start:%d/%m/%Y}"
        case _:
            return f"{start:%d/%m/%Y}"


def words(text: str) -> set[str]:
    found = re.findall(r"[a-z0-9]{3,}", plain_name(text))
    return {word[:6] for word in found if word not in STOP_WORDS}
