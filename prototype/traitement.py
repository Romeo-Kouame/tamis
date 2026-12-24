"""Pipeline simplifié : import, Parquet, statistiques, doublons, graphique et PDF."""

import csv
import json
import resource
import sys
from pathlib import Path

import duckdb

folder, file_format = Path(sys.argv[1]), sys.argv[2]
source = folder / "source"
if file_format == "xlsx":
    from python_calamine import CalamineWorkbook

    sheet = CalamineWorkbook.from_path(str(source)).get_sheet_by_index(0)
    source = folder / "source.csv"
    with source.open("w", newline="", encoding="utf-8") as file:
        csv.writer(file).writerows(sheet.iter_rows())
    del sheet

db = duckdb.connect(
    config={"memory_limit": "200MB", "threads": 1, "temp_directory": str(folder / "tmp")}
)
db.execute("CREATE TABLE t AS SELECT * FROM read_csv(?, all_varchar = true)", [str(source)])
db.execute(f"COPY t TO '{folder / 'raw.parquet'}' (FORMAT parquet)")
db.execute("SUMMARIZE t").fetchall()
rows, unique = db.execute(
    "SELECT (SELECT count(*) FROM t), (SELECT count(*) FROM (SELECT DISTINCT * FROM t))"
).fetchall()[0]
months = db.execute(
    "SELECT left(date, 7) AS mois, sum(try_cast(prix AS double)) FROM t GROUP BY 1 ORDER BY 1"
).fetchall()

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from fpdf import FPDF  # noqa: E402

plt.plot([m[1] for m in months])
plt.savefig(folder / "graphique.png")
pdf = FPDF()
pdf.add_page()
pdf.image(str(folder / "graphique.png"), w=150)
pdf.output(str(folder / "rapport.pdf"))

print(
    json.dumps(
        {
            "lignes": rows,
            "doublons": rows - unique,
            "mois": len(months),
            "pdf_ko": round((folder / "rapport.pdf").stat().st_size / 1000),
            "analyse_ram_max_mo": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1000),
        }
    )
)
