"""Crée deux fichiers fictifs d'un peu moins de 10 Mo."""

import csv
import random
import sys
from pathlib import Path

import xlsxwriter

HEADER = ["id", "date", "ville", "produit", "quantite", "prix", "email", "note"]


def row(i: int) -> list[object]:
    price: object = round(random.random() * 9000, 2)  # noqa: S311
    if random.random() < 0.05:  # noqa: S311
        price = random.choice(["N/A", "", "-"])  # noqa: S311
    return [
        i,
        f"2025-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}",  # noqa: S311
        random.choice(["Abidjan", "abidjan ", "Bouaké", "Korhogo"]),  # noqa: S311
        random.choice(["Riz", "Huile", "Savon", "Lait"]),  # noqa: S311
        random.randint(1, 50),  # noqa: S311
        price,
        f"client{random.randint(1, 40000)}@example.com",  # noqa: S311
        f"note {random.random()}",  # noqa: S311
    ]


random.seed(1)
folder = Path(sys.argv[1])
folder.mkdir(exist_ok=True)
with (folder / "test.csv").open("w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow(HEADER)
    i = 0
    while file.tell() < 10_000_000:
        i += 1
        writer.writerow(row(i))
book = xlsxwriter.Workbook(folder / "test.xlsx", {"constant_memory": True})
sheet = book.add_worksheet()
sheet.write_row(0, 0, HEADER)
for n in range(1, 165_001):
    sheet.write_row(n, 0, row(n))
book.close()
for name in ("test.csv", "test.xlsx"):
    print(name, round((folder / name).stat().st_size / 1e6, 1), "Mo")
