"""Crée la démo : un jeu fictif, passé dans le vrai moteur, dont le site affiche les résultats.

    uv run scripts/demo.py

Écrit datasets/demo.csv, web/app/data/ (résultats lus par la page), web/public/demo/ (fichiers) et
demo_cube.json dans l'API.
"""

import csv
import datetime as dt
import json
import random
import shutil
import sys
import tempfile
from pathlib import Path

import duckdb
from tamis_engine.cleaning import CorrectionKind, Decision
from tamis_engine.pipeline import complete, prepare

ROOT = Path(__file__).parent.parent
DATA, FILES = ROOT / "web" / "app" / "data", ROOT / "web" / "public" / "demo"
# Grosses ventes réelles, seulement inhabituelles.
KEPT = {"outliers-6", "outliers-7"}
OBJECTIVE = "Quels produits dois-je arrêter ?"
COLUMNS = ["Date", "Ville", "Produit", "Canal", "Quantité", "Prix unitaire", "Montant", "Marge",
           "Livraison"]  # fmt: skip
#            prix, taux de marge, fréquence
PRODUCTS = {
    "Riz 25 kg": (18500, 0.13, 8),
    "Huile 5 L": (7200, 0.12, 7),
    "Café": (4300, 0.24, 6),
    "Lait en poudre": (3400, 0.16, 5),
    "Sucre 5 kg": (4100, 0.09, 5),
    "Savon parfumé": (2600, -0.21, 6),
}
TOWNS = {"Abidjan": 9, "Bouaké": 5, "Yamoussoukro": 3, "San-Pédro": 3, "Korhogo": 4}
#          part de retards
LATE = {"Korhogo": 0.38}


def fr(value: float) -> str:
    return f"{value:.0f}" if value == int(value) else f"{value:.2f}".replace(".", ",")


def write_sales(path: Path) -> None:
    r = random.Random(2026)  # noqa: S311
    rows: list[list[str]] = []
    start = dt.date(2025, 1, 1)
    for i in range(365):
        day = start + dt.timedelta(i)
        # De 2 à 5 ventes par jour environ : l'activité progresse dans l'année.
        for _ in range(r.choice([1, 2, 3]) + (r.random() < i / 200) + (r.random() < i / 260)):
            product = r.choices(list(PRODUCTS), [p[2] for p in PRODUCTS.values()])[0]
            town = r.choices(list(TOWNS), list(TOWNS.values()))[0]
            price, rate, _ = PRODUCTS[product]
            price = round(price * r.uniform(0.96, 1.04) / 25) * 25
            quantity = max(1, round(r.gauss(9 if price < 10000 else 4, 3)))
            amount = quantity * price
            margin = round(amount * (rate + r.gauss(0, 0.05)))
            rows.append([
                day.strftime("%d/%m/%Y"), town, product,
                r.choices(["Boutique", "WhatsApp", "Site web"], [5, 4, 2])[0],
                str(quantity), f"{fr(price)} FCFA", f"{fr(amount)} FCFA", f"{fr(margin)} FCFA",
                "En retard" if r.random() < LATE.get(town, 0.09) else "À l'heure",
            ])  # fmt: skip
    for source in r.sample(range(len(rows) // 2), 14):
        rows.insert(r.randrange(len(rows) // 2, len(rows)), rows[source][:])

    used: set[tuple[int, int]] = set()

    def spoil(column: str, count: int, change: object, only: str | None = None) -> None:
        c = COLUMNS.index(column)
        free = [i for i, row in enumerate(rows) if (i, c) not in used and only in (None, row[c])]
        for i in r.sample(free, count):
            used.add((i, c))
            rows[i][c] = change(rows[i][c]) if callable(change) else str(change)

    spoil("Ville", 17, "ABJ", "Abidjan")
    spoil("Ville", 9, "abidjan", "Abidjan")
    spoil("Ville", 6, "Bouake", "Bouaké")
    spoil("Produit", 8, "Savon parfume", "Savon parfumé")
    spoil("Produit", 11, lambda v: f" {v} ")
    spoil("Quantité", 12, "")
    spoil("Quantité", 5, "N/A")
    spoil("Quantité", 3, "voir facture")
    spoil("Quantité", 4, "900")
    spoil("Date", 13, lambda v: dt.datetime.strptime(v, "%d/%m/%Y").date().isoformat())
    spoil("Livraison", 7, "?")
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, delimiter=";", lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerows(rows)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    source = ROOT / "datasets" / "demo.csv"
    write_sales(source)
    DATA.mkdir(parents=True, exist_ok=True)
    FILES.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        prepared = prepare(source, folder)
        # La démo montre aussi des refus : les cases vides ne sont pas remplies.
        answers = {
            c.id: Decision(c.kind is not CorrectionKind.FILL and c.id not in KEPT)
            for c in prepared.corrections
            if not c.safe
        }
        result = complete(folder, prepared, answers, name="ventes-2025.csv", objective=OBJECTIVE)
        for file in ("preview", "corrections", "result", "cube"):
            shutil.copyfile(folder / f"{file}.json", DATA / f"{file}.json")
        # L'API répond aux questions des visiteurs sur la même démo.
        shutil.copyfile(folder / "cube.json", ROOT / "api" / "src" / "tamis_api" / "demo_cube.json")
        for internal, public in {
            "report.pdf": "rapport.pdf", "slides.pptx": "presentation.pptx",
            "clean.csv": "donnees-propres.csv",
            "journal.json": "journal.json",
        }.items():  # fmt: skip
            shutil.copyfile(folder / internal, FILES / public)
        write_checks(folder / "clean.parquet")
    sizes = {path.name: path.stat().st_size for path in sorted(FILES.iterdir())}
    (DATA / "fichiers.json").write_text(json.dumps(sizes), encoding="utf-8", newline="\n")
    for decision in result["decisions"]:
        print(f"[{decision.confidence}] {decision.title}\n   {decision.evidence}")
    print(result["quality"], result["rows"])
    for path in [*DATA.iterdir(), *FILES.iterdir()]:
        print(f"{path.relative_to(ROOT)} : {path.stat().st_size / 1000:.0f} ko")


def write_checks(clean: Path) -> None:
    """Totaux calculés par DuckDB, que les tests du site comparent au calcul du navigateur."""
    cube = json.loads((DATA / "cube.json").read_text("utf-8"))
    r = random.Random(1)  # noqa: S311
    checks = []
    with duckdb.connect() as db:
        for _ in range(40):
            measure = r.choice(cube["measures"])
            where, filters = ["true"], {}
            for d in r.sample(cube["dimensions"], r.randint(0, 2)):
                kept = sorted(r.sample(range(len(d["values"])), r.randint(1, 2)))
                filters[d["id"]] = kept
                labels = ", ".join(
                    "'" + d["values"][i]["label"].replace("'", "''") + "'" for i in kept
                )
                where.append(f"c{d['id'][1:]} IN ({labels})")
            between = None
            if r.random() < 0.5:
                between = sorted(r.sample(range(len(cube["periods"])), 2))
                first, last = (cube["periods"][i] for i in between)
                where.append(f"date_trunc('{cube['period']}', c0) BETWEEN '{first}' AND '{last}'")
            column = measure["id"][1:].split("_")[0]
            value = f"c{column}"
            if measure["value"]:
                value = f"(c{column} = '{measure['value']}')::INT"
            row = db.execute(
                f"SELECT count(*), coalesce(sum({value}), 0), count({value})"  # noqa: S608
                f" FROM read_parquet(?) WHERE {' AND '.join(where)}",
                [str(clean)],
            ).fetchall()[0]
            checks.append(
                {"measure": measure["id"], "filters": filters, "between": between, "expected": row}
            )
    path = ROOT / "web" / "tests" / "cube.attendu.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(checks), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
