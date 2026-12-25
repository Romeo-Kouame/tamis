"""Crée les 5 jeux fictifs et la liste des erreurs placées dedans.

    uv run datasets/generer.py

Chaque jeu part d'un tableau propre. Les erreurs sont ajoutées ensuite, à des cellules différentes,
et notées dans attendus/<nom>.json : [type, colonne, ligne du fichier].
"""

import csv
import datetime as dt
import json
import random
import sys
from collections.abc import Callable
from pathlib import Path

import openpyxl

HERE = Path(__file__).parent
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
          "octobre", "novembre", "décembre"]  # fmt: skip
FIRST = ["Awa", "Koffi", "Mariam", "Yao", "Fatou", "Serge", "Aminata", "Didier", "Ines", "Moussa"]
LAST = ["Kouassi", "Traoré", "Koné", "Diabaté", "N'Guessan", "Ouattara", "Bamba", "Yapi", "Touré"]
type Cell = str | int | float | dt.date | None


class Dataset:
    def __init__(self, name: str, seed: int, columns: list[str], first_row: int = 2) -> None:
        self.name, self.columns, self.first_row = name, columns, first_row
        self.random = random.Random(seed)  # noqa: S311
        self.rows: list[list[Cell]] = []
        self.errors: list[tuple[str, str | None, int]] = []
        self.frozen: set[int] = set()  # lignes à laisser intactes
        self.used: set[tuple[int, int]] = set()

    def duplicate(self, count: int) -> None:
        """À appeler en premier : insère des copies plus bas dans le fichier."""
        for source in sorted(self.random.sample(range(len(self.rows) // 2), count), reverse=True):
            self.rows.insert(
                self.random.randrange(source + 1, len(self.rows)), self.rows[source][:]
            )
        seen: dict[str, int] = {}
        for i, row in enumerate(self.rows):
            key = repr(row)
            if key in seen:
                self.errors.append(("duplicate_row", None, i + self.first_row))
                self.frozen |= {i, seen[key]}
            else:
                seen[key] = i

    def inject(
        self, kind: str, column: str, count: int, change: Callable[[Cell], Cell], where: Cell = None
    ) -> None:
        c = self.columns.index(column)
        free = [
            i for i, row in enumerate(self.rows)
            if i not in self.frozen and (i, c) not in self.used and row[c] is not None
            and (where is None or row[c] == where)
        ]  # fmt: skip
        for i in self.random.sample(free, count):
            before = self.rows[i][c]
            self.rows[i][c] = change(before)
            assert self.rows[i][c] != before, (kind, column, before)  # noqa: S101
            self.used.add((i, c))
            self.errors.append((kind, column, i + self.first_row))

    def typo(self, value: Cell) -> Cell:
        """Oubli, échange ou remplacement d'une lettre."""
        text = str(value)
        spots = [i for i in range(1, len(text) - 1) if text[i].isalpha() and text[i + 1].isalpha()]
        while True:
            i = self.random.choice(spots)
            result = self.random.choice([
                text[:i] + text[i + 1 :],
                text[:i] + text[i + 1] + text[i] + text[i + 2 :],
                text[:i] + self.random.choice("aeiorst") + text[i + 1 :],
            ])  # fmt: skip
            if result.lower() != text.lower():
                return result

    def pick(self, *options: Cell) -> Callable[[Cell], Cell]:
        return lambda _: self.random.choice(options)

    def expected(self, types: dict[str, str], sensitive: list[str]) -> None:
        content = {
            "types": types,
            "sensibles": sensitive,
            "erreurs": sorted(self.errors, key=lambda e: (e[0], e[1] or "", e[2])),
        }
        text = json.dumps(content, ensure_ascii=False, indent=1).replace("[\n   ", "[")
        path = HERE / "attendus" / f"{self.name}.json"
        path.write_text(text + "\n", encoding="utf-8", newline="\n")
        print(f"{self.name} : {len(self.rows)} lignes, {len(self.errors)} erreurs")

    def write_csv(self, encoding: str, delimiter: str) -> None:
        with (HERE / f"{self.name}.csv").open("w", encoding=encoding, newline="") as file:
            writer = csv.writer(file, delimiter=delimiter)
            writer.writerow(self.columns)
            writer.writerows(self.rows)


def day(random_: random.Random, year: int = 2025) -> dt.date:
    return dt.date(year, 1, 1) + dt.timedelta(random_.randrange(365))


def fr(value: float, decimals: int = 2) -> str:
    return f"{value:.{decimals}f}".replace(".", ",")


def long_date(value: dt.date) -> str:
    return f"{value.day} {MONTHS[value.month - 1]} {value.year}"


def from_fr(text: Cell) -> dt.date:
    return dt.datetime.strptime(str(text), "%d/%m/%Y").date()


def ventes() -> None:
    """Commerce. CSV d'un Excel français : point-virgule, virgule décimale, Windows-1252."""
    columns = ["Date", "Ville", "Produit", "Quantité", "Prix unitaire", "Montant", "Client"]
    d = Dataset("ventes", 1, columns)
    prices = {"Riz 25 kg": 18500, "Huile 5 L": 7200, "Lait en poudre": 3400.5, "Sucre": 850,
              "Café": 2150.75, "Savon parfumé": 600, "Pâtes": 475.5}  # fmt: skip
    towns = (
        ["Abidjan"] * 9
        + ["Bouaké"] * 4
        + ["Yamoussoukro"] * 3
        + ["San-Pédro"] * 2
        + ["Korhogo"] * 2
    )
    for _ in range(800):
        product = d.random.choice(list(prices))
        quantity, price = d.random.randint(1, 30), prices[product] * d.random.uniform(0.95, 1.05)
        d.rows.append([
            day(d.random).strftime("%d/%m/%Y"), d.random.choice(towns), product, str(quantity),
            fr(price), fr(quantity * price), f"CL-{d.random.randint(1, 250):04d}",
        ])  # fmt: skip
    d.duplicate(12)
    d.inject("missing", "Quantité", 18, d.pick("", "N/A", "-"))
    d.inject("missing", "Client", 10, d.pick("", "?"))
    d.inject("variant", "Ville", 8, d.pick("ABJ"), "Abidjan")
    d.inject("variant", "Ville", 10, lambda v: str(v).upper())
    d.inject("variant", "Ville", 8, d.typo)
    d.inject("variant", "Produit", 9, lambda v: str(v).lower())
    d.inject("whitespace", "Produit", 12, lambda v: f" {v} ")
    d.inject("wrong_type", "Quantité", 6, d.pick("douze", "1O", "voir facture"))
    d.inject("wrong_type", "Date", 4, d.pick("31/02/2025", "15/13/2025"))
    d.inject("date_format", "Date", 9, lambda v: from_fr(v).isoformat())
    d.inject("outlier", "Quantité", 5, d.pick("950", "1200", "-4"))
    d.inject("outlier", "Prix unitaire", 4, d.pick("1850000,00", "7200000,00"))
    d.write_csv("cp1252", ";")
    d.expected(
        {"Date": "date", "Ville": "category", "Produit": "category", "Quantité": "number",
         "Prix unitaire": "number", "Montant": "number", "Client": "category"}, [],
    )  # fmt: skip


def consultations() -> None:
    """Santé. Classeur Excel avec un titre au-dessus du tableau et une feuille de notes vide."""
    columns = ["N° dossier", "Nom patient", "Téléphone", "Date de naissance", "Date visite",
               "Service", "Température", "Tension", "Durée (min)", "Assuré"]  # fmt: skip
    d = Dataset("consultations", 2, columns, first_row=4)
    services = ["Pédiatrie", "Maternité", "Médecine générale", "Ophtalmologie", "Dentaire"]
    for i in range(600):
        d.rows.append([
            f"D{i + 1:05d}", f"{d.random.choice(LAST)} {d.random.choice(FIRST)}",
            f"0{d.random.choice('157')}" + "".join(f" {d.random.randint(0, 99):02d}" for _ in range(4)),
            day(d.random, d.random.randint(1950, 2020)), day(d.random), d.random.choice(services),
            round(d.random.gauss(37.2, 0.5), 1), f"{d.random.randint(10, 15)}/{d.random.randint(6, 9)}",
            d.random.randint(8, 45), d.random.choice(["Oui", "Oui", "Non"]),
        ])  # fmt: skip
    d.duplicate(6)
    d.inject("missing", "Température", 25, lambda _: None)
    d.inject("missing", "Tension", 14, d.pick(None, "non renseigné"))
    d.inject("missing", "Assuré", 9, d.pick(None, "?"))
    d.inject("variant", "Service", 8, d.typo)
    d.inject(
        "variant", "Service", 9, lambda v: str(v).translate(str.maketrans("éÉ", "eE")), "Pédiatrie"
    )
    d.inject("whitespace", "Service", 7, lambda v: f"{v} ")
    d.inject("wrong_type", "Température", 6, d.pick("fièvre", "38..2", "3 7,5"))
    d.inject("wrong_type", "Date visite", 4, d.pick("30/02/2025", "à revoir"))
    d.inject("wrong_type", "Assuré", 4, d.pick("en cours", "à vérifier"))
    d.inject(
        "date_format", "Date visite", 8, lambda v: long_date(v) if isinstance(v, dt.date) else v
    )
    d.inject("outlier", "Température", 5, d.pick(3.72, 372, 73))
    d.inject("outlier", "Durée (min)", 4, d.pick(900, 1500, -20))
    d.inject(
        "outlier", "Date visite", 3, lambda v: v.replace(year=2052) if isinstance(v, dt.date) else v
    )
    d.inject("duplicate_id", "N° dossier", 1, d.pick("D00001"))
    book = openpyxl.Workbook()
    sheet = book.worksheets[0]
    sheet.title = "Visites 2025"
    for row in [["Centre de santé fictif, visites 2025"], [], columns, *d.rows]:
        sheet.append(row)
    book.create_sheet("Notes")
    book.save(HERE / "consultations.xlsx")
    d.expected(
        {"N° dossier": "identifier", "Nom patient": "category", "Téléphone": "identifier",
         "Date de naissance": "date", "Date visite": "date", "Service": "category",
         "Température": "number", "Tension": "category", "Durée (min)": "number",
         "Assuré": "boolean"},
        ["Nom patient", "Téléphone", "Date de naissance"],
    )  # fmt: skip


def notes() -> None:
    """École. CSV UTF-8 avec BOM, notes sur 20 à virgule décimale."""
    columns = ["matricule", "prenom", "classe", "matiere", "note", "date_devoir", "email_parent",
               "appreciation"]  # fmt: skip
    d = Dataset("notes", 3, columns)
    subjects = ["Mathématiques", "Français", "Anglais", "Histoire-Géographie", "Physique-Chimie"]
    remarks = ["Très bien", "Bien", "Assez bien", "Passable", "Insuffisant"]
    for _ in range(900):
        n = d.random.randint(1, 150)
        note = min(20.0, max(4.0, round(d.random.gauss(12, 2.4) * 2) / 2))
        d.rows.append([
            f"{n:05d}", FIRST[n % len(FIRST)], ["6e A", "6e B", "5e A", "5e B", "4e", "3e"][n % 6],
            d.random.choice(subjects), fr(note, 1), day(d.random).strftime("%d-%m-%Y"),
            f"parent{n}@example.org", remarks[min(4, max(0, int((18 - note) // 2.5)))],
        ])  # fmt: skip
    d.duplicate(10)
    d.inject("missing", "note", 30, d.pick("", "nd", "N/A"))
    d.inject("missing", "email_parent", 22, d.pick(""))
    d.inject("variant", "matiere", 12, lambda v: str(v).lower())
    d.inject("variant", "matiere", 10, d.typo)
    d.inject("variant", "matiere", 7, d.pick("Histoire Géographie"), "Histoire-Géographie")
    d.inject("variant", "classe", 8, d.pick("6E A", "6e a", "6eA "), "6e A")
    d.inject("whitespace", "matiere", 9, lambda v: str(v) + "  ")
    d.inject("wrong_type", "note", 8, d.pick("absent", "dispensé", "12,5,0"))
    d.inject("date_format", "date_devoir", 9, lambda v: str(v).replace("-", "/"))
    d.inject("outlier", "note", 6, d.pick("125,0", "145,0", "-12,0"))
    d.write_csv("utf-8-sig", ",")
    d.expected(
        {"matricule": "identifier", "prenom": "category", "classe": "category",
         "matiere": "category", "note": "number", "date_devoir": "date", "email_parent": "category",
         "appreciation": "category"},
        ["prenom", "email_parent"],
    )  # fmt: skip


def recoltes() -> None:
    """Agriculture. Fichier tabulé, dates et nombres au format international."""
    columns = ["parcelle", "culture", "region", "date_recolte", "surface_ha", "production_kg",
               "humidite", "cout"]  # fmt: skip
    d = Dataset("recoltes", 4, columns)
    crops = {"Cacao": 600, "Anacarde": 550, "Maïs": 1900, "Igname": 9000, "Riz paddy": 2600}
    regions = ["Nawa", "Haut-Sassandra", "Gôh", "Poro", "Bélier", "Marahoué"]
    for i in range(500):
        crop, area = d.random.choice(list(crops)), round(d.random.uniform(0.5, 9), 2)
        d.rows.append([
            f"P-{i + 1:04d}", crop, d.random.choice(regions), day(d.random).isoformat(), f"{area:.2f}",
            f"{area * crops[crop] * d.random.uniform(0.7, 1.3):,.1f}", f"{d.random.uniform(6, 16):.1f}%",
            f"{area * d.random.uniform(70000, 110000):,.0f} FCFA",
        ])  # fmt: skip
    d.duplicate(7)
    d.inject("missing", "humidite", 28, d.pick("", "NaN", "null"))
    d.inject("missing", "region", 11, d.pick("", "--"))
    d.inject("variant", "culture", 9, lambda v: str(v).upper())
    d.inject("variant", "culture", 6, d.typo, "Anacarde")
    d.inject("variant", "region", 8, d.pick("haut sassandra", "Haut Sassandra"), "Haut-Sassandra")
    d.inject("whitespace", "region", 8, lambda v: f"\u00a0{v}")
    d.inject("wrong_type", "surface_ha", 5, d.pick("env. 3", "2,5 ha", "inconnue"))
    d.inject(
        "date_format",
        "date_recolte",
        8,
        lambda v: dt.date.fromisoformat(str(v)).strftime("%d/%m/%Y"),
    )
    d.inject("outlier", "surface_ha", 5, d.pick("450.00", "820.00", "-3.20"))
    d.inject("outlier", "humidite", 4, d.pick("112.0%", "140.0%"))
    d.inject("mixed_unit", "cout", 6, lambda v: str(v).replace("FCFA", "€"))
    d.inject("duplicate_id", "parcelle", 1, d.pick("P-0001"))
    d.write_csv("utf-8", "\t")
    d.expected(
        {"parcelle": "identifier", "culture": "category", "region": "category",
         "date_recolte": "date", "surface_ha": "number", "production_kg": "number",
         "humidite": "number", "cout": "number"}, [],
    )  # fmt: skip


def livraisons() -> None:
    """Transport. Codes postaux à zéro initial, heures, textes avec virgules et retours à la ligne."""
    columns = ["commande", "expedie_le", "code_postal", "transporteur", "poids_kg", "distance_km",
               "statut", "commentaire"]  # fmt: skip
    d = Dataset("livraisons", 5, columns)
    statuses = ["Livré"] * 7 + ["En cours"] * 2 + ["Retourné"]
    comments = [
        "",
        "Laisser au gardien, 2e porte",
        "Appeler avant\nde livrer",
        'Colis dit "fragile"',
    ]
    for i in range(700):
        moment = dt.datetime.combine(
            day(d.random), dt.time(d.random.randint(6, 20), d.random.randint(0, 59))
        )
        d.rows.append([
            f"CMD{10000 + i}", moment.isoformat(sep=" "), d.random.choice(["01000", "06200", "13008", "59000", "75011"]),
            d.random.choice(["Rapido", "TransEx", "Colis Plus", "Navette du Sud"]),
            f"{d.random.uniform(0.4, 28):.2f}", str(d.random.randint(4, 780)), d.random.choice(statuses),
            f"{d.random.choice(comments)} n°{i}".strip(),
        ])  # fmt: skip
    d.duplicate(9)
    d.inject("missing", "poids_kg", 24, d.pick("", "null", "-"))
    d.inject("missing", "statut", 10, d.pick("", "N/A"))
    d.inject("variant", "statut", 9, d.pick("LIVRE", "livré", "Livre"), "Livré")
    d.inject("variant", "transporteur", 9, d.pick("TransEx.", "Trans-Ex", "Transex"), "TransEx")
    d.inject("variant", "transporteur", 7, d.typo, "Navette du Sud")
    d.inject("whitespace", "transporteur", 9, lambda v: f"  {v}")
    d.inject("wrong_type", "poids_kg", 6, d.pick("léger", "2.5.1", "?? kg"))
    d.inject("wrong_type", "expedie_le", 4, d.pick("2025-02-30 10:00:00", "demain"))
    d.inject("outlier", "poids_kg", 5, d.pick("2500.00", "1800.00", "-7.50"))
    d.inject("outlier", "distance_km", 4, d.pick("45000", "98000"))
    d.inject("duplicate_id", "commande", 1, d.pick("CMD10000"))
    d.write_csv("utf-8", ",")
    d.expected(
        {"commande": "identifier", "expedie_le": "date", "code_postal": "identifier",
         "transporteur": "category", "poids_kg": "number", "distance_km": "number",
         "statut": "category", "commentaire": "text"}, [],
    )  # fmt: skip


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    (HERE / "attendus").mkdir(exist_ok=True)
    for build in (ventes, consultations, notes, recoltes, livraisons):
        build()
