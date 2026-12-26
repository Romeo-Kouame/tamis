"""Crée les 4 modèles à remplir et leurs exemples fictifs, proposés sur « Nouvelle analyse ».

uv run scripts/modeles.py            écrit web/public/modeles/
uv run scripts/modeles.py verifier   passe chaque exemple dans le vrai moteur
"""

import csv
import datetime as dt
import random
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

import openpyxl
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from tamis_engine.cleaning import Decision
from tamis_engine.pipeline import complete, prepare

TARGET = Path(__file__).parent.parent / "web" / "public" / "modeles"
DAY, NUMBER = "dd/mm/yyyy", "#,##0"
type Rows = list[list[str]]

# Colonnes de chaque modèle : titre, ce qu'il faut y écrire, format des cases.
MODELS: dict[str, list[tuple[str, str, str | None]]] = {
    "ventes": [
        ("Date", "Le jour de la vente.", DAY),
        ("Point de vente", "La boutique, le marché ou la ville.", None),
        ("Article", "Toujours écrit de la même façon.", None),
        ("Quantité", "Le nombre vendu.", NUMBER),
        ("Montant", "Ce que le client a payé en tout.", NUMBER),
        ("Marge", "Montant moins ce que l'article vous a coûté.", NUMBER),
    ],
    "stock": [
        ("Date", "Le jour du comptage.", DAY),
        ("Rayon", "La famille de l'article.", None),
        ("Article", "Toujours écrit de la même façon.", None),
        ("Stock restant", "Le nombre compté.", NUMBER),
        ("Vendus dans la semaine", "Le nombre vendu depuis le dernier comptage.", NUMBER),
        ("Valeur du stock", "Stock restant multiplié par le prix d'achat.", NUMBER),
        ("Jours de rupture", "Jours de la semaine où l'article a manqué, de 0 à 7.", NUMBER),
    ],
    "depenses": [
        ("Date", "Le jour du paiement.", DAY),
        ("Catégorie", "Loyer, transport, achats, etc.", None),
        ("Bénéficiaire", "À qui l'argent est allé. Évitez les noms de personnes.", None),
        ("Moyen de paiement", "Espèces, mobile money, virement.", None),
        ("Montant", "Ce qui a été payé.", NUMBER),
        ("Justificatif", "Oui s'il y a un reçu, sinon Non.", None),
    ],
    "notes": [
        ("Date", "Le jour du devoir.", DAY),
        ("Numéro de l'élève", "Un numéro plutôt que le nom : Tamis n'a pas besoin du nom.", None),
        ("Classe", "Par exemple 3e A.", None),
        ("Matière", "Toujours écrite de la même façon.", None),
        ("Note", "Sur 20.", "0.00"),
        ("Heures d'absence", "Dans la matière, depuis le devoir précédent.", NUMBER),
    ],
}


def day(r: random.Random, i: int, count: int) -> str:
    start = dt.date(2025, 1, 6) + dt.timedelta(i * 355 // count)
    return (start + dt.timedelta(r.randrange(5))).strftime("%d/%m/%Y")


def ventes(r: random.Random) -> Rows:
    #          prix, taux de marge, fréquence
    items = {
        "Pagne": (6500, 0.28, 6), "Sandales": (4500, 0.31, 7), "Sac à main": (9000, 0.25, 4),
        "Chemise": (5500, 0.22, 6), "Parapluie": (3000, -0.18, 5), "Ceinture": (2500, 0.35, 4),
    }  # fmt: skip
    rows = []
    for i in range(420):
        item = r.choices(list(items), [v[2] for v in items.values()])[0]
        price, rate, _ = items[item]
        count = r.randint(1, 6)
        paid = count * round(price * r.uniform(0.93, 1.05) / 100) * 100
        shop = r.choices(["Treichville", "Adjamé", "Cocody", "Yopougon"], [4, 5, 3, 4])[0]
        margin = round(paid * (rate + r.gauss(0, 0.05)))
        rows.append([day(r, i, 420), shop, item, str(count), str(paid), str(margin)])
    return rows


def stock(r: random.Random) -> Rows:
    shelves = {
        "Boissons": ["Eau 1,5 L", "Jus d'ananas", "Bissap"],
        "Épicerie": ["Riz 5 kg", "Attiéké", "Sucre 1 kg", "Huile 1 L"],
        "Hygiène": ["Savon", "Dentifrice", "Lessive"],
        "Papeterie": ["Cahier", "Stylo"],
    }
    missing = {"Boissons": 0.7, "Épicerie": 0.25, "Hygiène": 0.2, "Papeterie": 0.15}
    pairs = [(s, a) for s, items in shelves.items() for a in items]
    rows = []
    for week in range(36):
        for shelf, item in pairs:
            out = r.random() < missing[shelf]
            left = r.randint(0, 25) if out else r.randint(8, 90)
            cost = 300 + 150 * (len(item) % 9)
            date = (dt.date(2025, 1, 6) + dt.timedelta(week * 7)).strftime("%d/%m/%Y")
            sold = str(r.randint(20, 80) if shelf == "Boissons" else r.randint(5, 45))
            days = str(r.randint(1, 5) if out else 0)
            rows.append([date, shelf, item, str(left), sold, str(left * cost), days])
    return rows


def depenses(r: random.Random) -> Rows:
    kinds = {
        "Achats": (42000, 7, "Grossiste"), "Transport": (9000, 8, "Transporteur"),
        "Électricité": (31000, 2, "CIE"), "Loyer": (90000, 1, "Propriétaire du local"),
        "Communication": (12000, 3, "Opérateur"), "Entretien": (15000, 2, "Prestataire"),
    }  # fmt: skip
    rows = []
    for i in range(360):
        kind = r.choices(list(kinds), [v[1] for v in kinds.values()])[0]
        usual, _, who = kinds[kind]
        paid = round(usual * r.uniform(0.7, 1.35) / 100) * 100
        means = r.choices(["Espèces", "Mobile money", "Virement"], [5, 4, 2])[0]
        proof = "Non" if r.random() < (0.45 if means == "Espèces" else 0.06) else "Oui"
        rows.append([day(r, i, 360), kind, who, means, str(paid), proof])
    return rows


def notes(r: random.Random) -> Rows:
    subjects = {"Français": 11.8, "Mathématiques": 8.4, "Anglais": 12.4, "SVT": 11.9, "EPS": 14.2}
    groups = {"3e A": 0.6, "3e B": -0.3, "3e C": 0.2}
    level = {n: r.gauss(0, 1.8) for n in range(1, 31)}
    rows = []
    for i in range(450):
        pupil = r.randint(1, 30)
        group = list(groups)[pupil % 3]
        subject = r.choice(list(subjects))
        away = r.choices([0, 1, 2, 4, 6, 8], [9, 4, 3, 2, 1, 1])[0]
        mark = subjects[subject] + groups[group] + level[pupil] - 0.45 * away + r.gauss(0, 1.6)
        mark = min(20, max(1, round(mark * 2) / 2))
        written = f"{mark:g}".replace(".", ",")
        rows.append([day(r, i, 450), f"E{pupil:03}", group, subject, written, str(away)])
    return rows


EXAMPLES: dict[str, tuple[Callable[[random.Random], Rows], str]] = {
    "ventes": (ventes, "Quels articles dois-je arrêter ?"),
    "stock": (stock, "Quels rayons sont le plus souvent en rupture ?"),
    "depenses": (depenses, "Quelles dépenses n'ont pas de justificatif ?"),
    "notes": (notes, "Dans quelle matière les notes sont-elles les plus basses ?"),
}


def spoil(rows: Rows, r: random.Random) -> None:
    """Quelques défauts courants : des doublons, des cases vides, une même valeur écrite autrement.

    Un exemple trop propre ne montrerait pas le nettoyage.
    """
    for source in r.sample(range(len(rows) // 2), 5):
        rows.insert(r.randrange(len(rows) // 2, len(rows)), rows[source][:])
    for i in r.sample(range(len(rows)), 14):
        rows[i][2] = f" {rows[i][2]}" if i % 2 else rows[i][2].lower()
    for i in r.sample(range(len(rows)), 6):
        rows[i][4] = ""


def write_model(name: str) -> None:
    book = openpyxl.Workbook()
    book.remove(book.worksheets[0])
    sheet = book.create_sheet(name.capitalize())
    for i, (title, help_, form) in enumerate(MODELS[name], start=1):
        cell = sheet.cell(1, i, title)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="2A349F")
        cell.alignment = Alignment(vertical="center")
        cell.comment = Comment(help_, "Tamis", width=240, height=70)
        letter = get_column_letter(i)
        sheet.column_dimensions[letter].width = max(15, len(title) + 5)
        if form:
            for row in range(2, 501):
                sheet.cell(row, i).number_format = form
    sheet.row_dimensions[1].height = 26
    sheet.freeze_panes = "A2"
    book.properties.creator = "Tamis"
    book.properties.created = book.properties.modified = dt.datetime(2026, 1, 1)
    book.save(TARGET / f"modele-{name}.xlsx")


def write_example(name: str) -> None:
    r = random.Random(f"tamis {name}")  # noqa: S311
    rows = EXAMPLES[name][0](r)
    spoil(rows, r)
    with (TARGET / f"exemple-{name}.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, delimiter=";", lineterminator="\n")
        writer.writerow([title for title, _, _ in MODELS[name]])
        writer.writerows(rows)


def check(name: str) -> None:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)
        prepared = prepare(TARGET / f"exemple-{name}.csv", path)
        answers = {c.id: Decision(True) for c in prepared.corrections if not c.safe}
        question = EXAMPLES[name][1]
        result = complete(path, prepared, answers, name=name, objective=question)
    print(f"\n{name} : {question}\n{result['quality']} {result.get('message') or ''}")
    for d in result["decisions"]:
        print(f"  [{d.confidence}] {d.title}\n      {d.evidence}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    TARGET.mkdir(parents=True, exist_ok=True)
    for name in MODELS:
        if sys.argv[1:] == ["verifier"]:
            check(name)
        else:
            write_model(name)
            write_example(name)
    if not sys.argv[1:]:
        for path in sorted(TARGET.iterdir()):
            print(f"{path.name} : {path.stat().st_size / 1000:.0f} ko")


if __name__ == "__main__":
    main()
