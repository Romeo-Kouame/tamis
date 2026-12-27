"""Import (F2) : du fichier reçu à raw.parquet, tout en texte."""

import csv
import hashlib
import re
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import chain, islice
from pathlib import Path
from statistics import median_low
from typing import Any
from unicodedata import category

import duckdb

from tamis_engine.database import connect
from tamis_engine.errors import FileRejected
from tamis_engine.readers import Limits, Row, open_source

SAMPLE = 200
DATA_LIKE = re.compile(
    r"[+-]?\d[\d \u00a0\u202f.,]*%?|\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}.*|[^@\s]+@[^@\s]+\.\w+"
)
YEAR = re.compile(r"(19|20)\d\d")


@dataclass(frozen=True)
class OverflowRow:
    """Ligne plus longue que le tableau. Les valeurs en trop, sans colonne, sont gardées ici."""

    row: int
    values: tuple[str, ...]


@dataclass(frozen=True)
class Imported:
    columns: tuple[str, ...]  # la colonne i s'appelle c{i} dans raw.parquet
    rows: int
    file_format: str
    sha256: str
    encoding: str | None
    delimiter: str | None
    sheet: str | None
    skipped_top_rows: int  # titres ou lignes au-dessus du tableau
    header_found: bool
    short_rows: int  # lignes de CSV auxquelles il manque des cellules
    overflow_rows: tuple[OverflowRow, ...]
    assembled: dict[str, Any] | None = None  # plusieurs tableaux réunis : comment


def import_file(
    path: Path, folder: Path, limits: Limits | None = None, sheet: str | None = None
) -> Imported:
    """Écrit folder/raw.parquet. Lève FileRejected ou SheetRequired."""
    limits = limits or Limits()
    source = open_source(path, limits, sheet)
    filled = ((n, row) for n, row in source.rows if any(cell.strip() for cell in row))
    sample = list(islice(filled, SAMPLE))
    if not sample:
        raise FileRejected("empty_file", "Ce fichier ne contient aucune donnée.")

    header_at = _header_position(sample)
    header = [cell.strip() for cell in sample[header_at][1]]
    header_found = not _is_data(header)
    width = _width(header, sample[header_at:])
    if width > limits.columns:
        raise FileRejected(
            "too_many_columns",
            f"Ce fichier a {width} colonnes, pour {limits.columns} au maximum."
            " Gardez seulement les colonnes utiles.",
        )
    columns = _names(header if header_found else [], width)
    data = chain(sample[header_at + header_found :], filled)

    overflow: list[OverflowRow] = []
    csv_width = len(sample[header_at][1]) if source.file_format == "csv" else None
    normalized = folder / "normalized.csv"
    try:
        rows, short_rows = _write(data, normalized, width, csv_width, limits, overflow)
        if not rows:
            raise FileRejected("no_data", "Ce fichier contient des titres mais aucune ligne.")
        _to_parquet(normalized, folder, width)
    finally:
        normalized.unlink(missing_ok=True)

    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    return Imported(
        columns=columns,
        rows=rows,
        file_format=source.file_format,
        sha256=digest,
        encoding=source.encoding,
        delimiter=source.delimiter,
        sheet=source.sheet,
        skipped_top_rows=header_at,
        header_found=header_found,
        short_rows=short_rows,
        overflow_rows=tuple(overflow),
    )


def _size(row: list[str]) -> int:
    """Nombre de cellules jusqu'à la dernière remplie."""
    return max((i for i, cell in enumerate(row, 1) if cell.strip()), default=0)


def _header_position(sample: list[Row]) -> int:
    """Saute les titres placés au-dessus du tableau : ils remplissent peu de cellules."""
    counts = [sum(bool(cell.strip()) for cell in row) for _, row in sample]
    usual = median_low(counts)
    return next((i for i, count in enumerate(counts[:20]) if count >= 0.6 * usual), 0)


def _is_data(header: list[str]) -> bool:
    """Vrai si la première ligne est déjà une donnée. Une année peut être un titre."""
    return any(DATA_LIKE.fullmatch(cell) and not YEAR.fullmatch(cell) for cell in header)


def _width(header: list[str], sample: list[Row]) -> int:
    sizes = sorted((_size(row) for _, row in sample), reverse=True)
    common = sizes[len(sizes) // 20]  # largeur atteinte par plus d'une ligne sur vingt
    return max(_size(header), common if len(sizes) >= 20 else 0, 1)


def _names(header: list[str], width: int) -> tuple[str, ...]:
    names: list[str] = []
    used: set[str] = set()
    for i in range(width):
        base = " ".join(header[i].split()) if i < len(header) else ""
        base = "".join(c for c in base if category(c) != "Cc")[:100].strip()
        base = base or f"colonne_{i + 1}"
        name, n = base, 2
        while name.lower() in used:
            name, n = f"{base} ({n})", n + 1
        used.add(name.lower())
        names.append(name)
    return tuple(names)


def _write(
    data: Iterator[Row],
    target: Path,
    width: int,
    csv_width: int | None,
    limits: Limits,
    overflow: list[OverflowRow],
) -> tuple[int, int]:
    rows = short_rows = 0
    with target.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        for number, row in data:
            rows += 1
            if rows * width > limits.cells:
                raise FileRejected(
                    "too_many_cells",
                    "Ce tableau a trop de cellules. Réduisez le nombre de lignes ou de colonnes.",
                )
            extra = tuple(cell for cell in row[width:] if cell.strip())
            if extra:
                overflow.append(OverflowRow(number, extra))
            short_rows += csv_width is not None and len(row) < csv_width
            cells = row[:width] + [""] * (width - len(row))
            writer.writerow([number, *map(_plain_lines, cells)])
    return rows, short_rows


def _plain_lines(cell: str) -> str:
    """Une seule sorte de retour à la ligne dans les cellules, et aucun caractère nul."""
    if "\r" in cell or "\0" in cell:
        return cell.replace("\0", "").replace("\r\n", "\n").replace("\r", "\n")
    return cell


def _to_parquet(source: Path, folder: Path, width: int) -> None:
    columns = {"n": "BIGINT"} | {f"c{i}": "VARCHAR" for i in range(width)}
    with connect(folder / "tmp") as db:
        db.read_csv(
            str(source),
            columns=columns,
            header=False,
            delimiter=",",
            quotechar='"',
            escapechar='"',
            lineterminator=duckdb.CSVLineTerminator.LINE_FEED,
            auto_detect=False,
            strict_mode=True,
            max_line_size=32 * 1024 * 1024,
        ).write_parquet(str(folder / "raw.parquet"), compression="zstd")
