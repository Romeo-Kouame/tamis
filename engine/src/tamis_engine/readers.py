"""Lecture d'un CSV ou d'un Excel, ligne par ligne et tout en texte."""

import codecs
import csv
import datetime as dt
import re
import struct
import zipfile
import zlib
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import BinaryIO
from xml.parsers import expat

from python_calamine import CalamineError, CalamineSheet, CalamineWorkbook, SheetVisibleEnum

from tamis_engine.errors import FileRejected, SheetRequired

Row = tuple[int, list[str]]  # numéro de ligne dans le fichier d'origine, cellules


@dataclass(frozen=True)
class Limits:
    """Valeurs en ligne. En local, elles peuvent être relevées selon le PC."""

    file_bytes: int = 10 * 1024 * 1024
    unzipped_bytes: int = 100 * 1024 * 1024
    cells: int = 3_000_000
    columns: int = 200


@dataclass(frozen=True)
class Source:
    file_format: str  # "csv" ou "xlsx"
    rows: Iterator[Row]
    encoding: str | None = None
    delimiter: str | None = None
    sheet: str | None = None


NOT_A_TABLE = {
    b"%PDF": "un PDF",
    b"\x89PNG": "une image",
    b"\xff\xd8\xff": "une image",
    b"GIF8": "une image",
    b"Rar!": "une archive",
    b"7z\xbc\xaf": "une archive",
    b"\x1f\x8b": "une archive",
    b"MZ": "un programme",
    b"PAR1": "un fichier Parquet",
}


def check_file(path: Path, limits: Limits | None = None) -> str:
    """Contrôle à la réception, sans lire le tableau : « csv », « xlsx » ou FileRejected."""
    limits = limits or Limits()
    if _is_archive(path, limits):
        _check_archive(path, limits)
        return "xlsx"
    return _open_csv(path).file_format


def open_source(path: Path, limits: Limits, sheet: str | None = None) -> Source:
    if _is_archive(path, limits):
        return _open_excel(path, limits, sheet)
    return _open_csv(path)


def _is_archive(path: Path, limits: Limits) -> bool:
    """Reconnaît le vrai type du fichier par son contenu, jamais par son nom."""
    size = path.stat().st_size
    if size == 0:
        raise FileRejected("empty_file", "Ce fichier est vide. Vérifiez votre export.")
    if size > limits.file_bytes:
        limit = f"{limits.file_bytes // 1024**2} Mo"
        raise FileRejected("too_large", f"Ce fichier dépasse {limit}. Réduisez-le.")
    with path.open("rb") as file:
        head = file.read(8)
    if head.startswith(b"PK"):
        return True
    if head == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        raise FileRejected(
            "old_or_protected",
            "Ce fichier Excel est protégé par un mot de passe ou dans l'ancien format .xls."
            " Enregistrez-le en .xlsx, sans mot de passe.",
        )
    for signature, what in NOT_A_TABLE.items():
        if head.startswith(signature):
            raise FileRejected("unsupported", f"Ce fichier est {what}. Envoyez un CSV ou un .xlsx.")
    return False


# --- CSV ---


def _open_csv(path: Path) -> Source:
    content = path.read_bytes()
    encoding = _encoding(content)
    start = content[:400_000].decode(encoding, errors="ignore")
    if not start.strip():
        raise FileRejected("empty_file", "Ce fichier est vide. Vérifiez votre export.")
    if start.lstrip()[:1] in "<{" or start.lstrip()[:2] in ("[{", "[["):
        raise FileRejected(
            "unsupported", "Ce fichier est une page web ou du JSON. Envoyez un CSV ou un .xlsx."
        )
    del content
    declared = re.match(r"sep=(.)\r?\n", start, re.IGNORECASE)  # ligne ajoutée par Excel
    delimiter = declared[1] if declared else _delimiter(start)
    return Source("csv", _csv_rows(path, encoding, delimiter, bool(declared)), encoding, delimiter)


def _encoding(content: bytes) -> str:
    if content.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        encodings = ["utf-16"]
    elif b"\0" in content:
        encodings = []
    else:
        encodings = ["utf-8-sig", "cp1252"]
    for encoding in encodings:
        try:
            text = content.decode(encoding)
        except UnicodeDecodeError:
            continue
        controls = len(re.findall(r"[\x00-\x08\x0e-\x1f]", text))
        if controls * 1000 <= len(text):
            return encoding
    raise FileRejected(
        "unreadable", "Ce fichier n'est pas un texte lisible. Réexportez-le en CSV UTF-8 ou .xlsx."
    )


def _delimiter(start: str) -> str:
    """Le bon séparateur donne le même nombre de colonnes partout, le plus grand possible."""
    sample = start.splitlines()[:200]
    if len(start) >= 400_000 and len(sample) < 200:
        sample = sample[:-1] or sample
    best, best_score = ",", (0.0, 0)
    for delimiter in ",;\t|":
        try:
            widths = Counter(len(row) for row in csv.reader(sample, delimiter=delimiter) if row)
        except csv.Error:
            continue
        width, count = max(widths.items(), key=lambda w: (w[1], w[0]), default=(1, 0))
        # Arrondi : quelques lignes abîmées ne doivent pas faire changer de séparateur.
        score = (round(count / max(1, widths.total()), 1), width)
        if width > 1 and score > best_score:
            best, best_score = delimiter, score
    return best


def _csv_rows(path: Path, encoding: str, delimiter: str, skip_first: bool) -> Iterator[Row]:
    with path.open(encoding=encoding, newline="") as file:
        reader = csv.reader(file, delimiter=delimiter)
        try:
            # Numéro de ligne tel qu'Excel l'affiche : un texte sur deux lignes n'en compte qu'une.
            for number, row in enumerate(reader, start=1):
                if not (skip_first and number == 1):
                    yield number, row
        except csv.Error:
            raise FileRejected(
                "malformed",
                f"La lecture s'est arrêtée vers la ligne {reader.line_num} : un guillemet n'est"
                " sans doute pas refermé. Corrigez cette ligne, puis renvoyez le fichier.",
            ) from None


# --- Excel ---

REFERENCE = re.compile(r"([A-Za-z]{1,3})([1-9]\d{0,6})")


def _open_excel(path: Path, limits: Limits, sheet: str | None) -> Source:
    _check_archive(path, limits)
    try:
        book = CalamineWorkbook.from_path(str(path))
        visible = [
            m.name for m in book.sheets_metadata if m.visible == SheetVisibleEnum.Visible
        ] or book.sheet_names
        if sheet is not None:
            if sheet not in book.sheet_names:
                raise FileRejected("unknown_sheet", "Cette feuille n'existe pas dans le classeur.")
            return Source("xlsx", _excel_rows(book.get_sheet_by_name(sheet)), sheet=sheet)
        filled: dict[str, CalamineSheet] = {}
        for name in visible:
            candidate = book.get_sheet_by_name(name)
            if candidate.start is not None and candidate.height > 1:
                filled[name] = candidate
        if not filled:
            raise FileRejected("no_data", "Aucune feuille de ce classeur ne contient de tableau.")
        if len(filled) > 1:
            raise SheetRequired(list(filled))
        name, only = filled.popitem()
        return Source("xlsx", _excel_rows(only), sheet=name)
    except CalamineError:
        raise _damaged() from None


def _damaged() -> FileRejected:
    return FileRejected(
        "damaged",
        "Ce fichier Excel est abîmé. Ouvrez-le dans Excel, puis enregistrez-le à nouveau.",
    )


UNREADABLE = (
    zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError, OSError,
    expat.ExpatError, ValueError,
)  # fmt: skip


def _check_archive(path: Path, limits: Limits) -> None:
    """Un .xlsx est une archive : on mesure son contenu réel avant de l'ouvrir."""
    too_big = FileRejected(
        "too_large_unzipped",
        "Ce classeur est trop volumineux une fois ouvert. Gardez seulement la feuille utile.",
    )
    try:
        with zipfile.ZipFile(path) as archive:
            files = {_plain(i.filename): i for i in archive.infolist()}
            if "xl/workbook.xml" not in files:
                raise FileRejected(
                    "unsupported",
                    "Cette archive n'est pas un classeur .xlsx. Envoyez un CSV ou un .xlsx.",
                )
            if sum(i.file_size for i in archive.infolist()) > limits.unzipped_bytes:
                raise too_big
            # Deux fichiers du même nom : ce programme et le lecteur Excel pourraient en lire un
            # différent. « & » et « % » pourraient aussi être compris de deux façons.
            if len(files) < len(archive.infolist()) or any("&" in n or "%" in n for n in files):
                raise _damaged()
            with path.open("rb") as raw:
                for info in files.values():
                    _verify(raw, info)
            room = limits.cells  # pour tout le classeur : ses feuilles sont ouvertes ensemble
            for name in _sheets(archive, files):
                room -= _extent(archive, files[name], room)
                if room < 0:
                    raise too_big
    except UNREADABLE:
        raise _damaged() from None


def _plain(name: str) -> str:
    """Le lecteur Excel ne distingue ni les majuscules, ni le sens des barres."""
    return name.replace("\\", "/").lower()


def _verify(raw: BinaryIO, info: zipfile.ZipInfo) -> None:
    """Décompresse par petits morceaux et compare à la taille annoncée.

    « testzip » ne suffit pas : il s'arrête à la taille annoncée, et ouvre d'un seul bloc les
    compressions qu'Excel n'utilise jamais.
    """
    if info.flag_bits & 1 or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
        raise _damaged()
    raw.seek(info.header_offset)
    header = raw.read(30)
    if len(header) < 30 or header[:4] != b"PK\x03\x04":
        raise _damaged()
    raw.seek(sum(struct.unpack("<HH", header[26:30])), 1)
    inflate = zlib.decompressobj(-15) if info.compress_type == zipfile.ZIP_DEFLATED else None
    left, size, crc = info.compress_size, 0, 0
    while left and (chunk := raw.read(min(left, 1 << 16))):
        left -= len(chunk)
        while chunk:
            data = inflate.decompress(chunk, 1 << 20) if inflate else chunk
            chunk = inflate.unconsumed_tail if inflate else b""
            size, crc = size + len(data), zlib.crc32(data, crc)
            if size > info.file_size:
                raise _damaged()
    if left or size != info.file_size or crc != info.CRC or (inflate and not inflate.eof):
        raise _damaged()


def _sheets(archive: zipfile.ZipFile, files: dict[str, zipfile.ZipInfo]) -> set[str]:
    """Le dossier habituel des feuilles, et celles que le classeur range ailleurs."""
    found = {n for n in files if n.startswith("xl/worksheets/") and n.endswith(".xml")}
    ids: set[str] = set()
    targets: list[tuple[str, str]] = []

    def start(tag: str, attributes: dict[str, str]) -> None:
        match tag.rpartition(":")[2]:
            case "sheet":
                ids.update(attributes.values())
            case "Relationship":
                targets.append((attributes.get("Id", ""), _plain(attributes.get("Target", ""))))

    for part in ("xl/workbook.xml", "xl/_rels/workbook.xml.rels"):
        if part in files:
            parser = expat.ParserCreate()
            parser.StartElementHandler = start
            parser.StartDoctypeDeclHandler = _refuse
            parser.Parse(archive.read(files[part]), True)
    for id_, target in targets:
        if id_ not in ids:
            continue
        name = target.lstrip("/") if target.startswith(("/", "xl/")) else f"xl/{target}"
        if name not in files:
            raise _damaged()
        found.add(name)
    return found


def _refuse(*_: object) -> None:
    raise _damaged()  # Excel n'en écrit jamais ; sert à piéger les lecteurs XML


def _extent(archive: zipfile.ZipFile, name: zipfile.ZipInfo, room: int) -> int:
    """Cases du rectangle à charger, jusqu'à la dernière cellule remplie.

    Une seule cellule très éloignée suffirait à saturer la mémoire. Le fichier est lu par un vrai
    lecteur XML : un motif de texte se laisse tromper, et peut tourner pendant des heures.
    """
    height = width = row = column = at = met = 0

    def start(tag: str, attributes: dict[str, str]) -> None:
        nonlocal height, width, row, column, at, met
        tag = tag.rpartition(":")[2]
        if tag == "c":
            met += 1  # même vide, une cellule se lit : leur nombre est borné aussi
            if reference := attributes.get("r"):
                if not (found := REFERENCE.fullmatch(reference)):
                    raise _damaged()
                column, at = _column_number(found[1]), int(found[2])
            else:
                column, at = column + 1, row
        elif tag in ("v", "is", "f"):  # la cellule a un contenu, pas seulement un style
            height, width = max(height, at), max(width, column)
        elif tag == "row":
            row, column = int(attributes.get("r", row + 1)), 0

    parser = expat.ParserCreate()
    parser.StartElementHandler = start
    parser.StartDoctypeDeclHandler = _refuse
    with archive.open(name) as file:
        while chunk := file.read(1 << 20):
            parser.Parse(chunk)
            if max(height * width, met) > room:
                return room + 1
    parser.Parse(b"", True)
    return max(height * width, met)


@cache
def _column_number(letters: str) -> int:
    number = 0
    for letter in letters.upper():
        number = number * 26 + ord(letter) - 64
    return number


def _excel_rows(sheet: CalamineSheet) -> Iterator[Row]:
    for number, row in enumerate(sheet.iter_rows(), start=1):
        yield number, [_excel_text(value) for value in row]


def _excel_text(value: object) -> str:
    match value:
        case bool():
            return "true" if value else "false"
        case float() if value.is_integer() and abs(value) < 1e15:
            return str(int(value))
        case float():
            return format(value, ".15g")  # la précision d'Excel
        case dt.datetime():
            return value.isoformat(sep=" ")
        case dt.date() | dt.time():
            return value.isoformat()
        case _:
            return str(value)
