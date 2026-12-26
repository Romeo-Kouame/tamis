import struct
import time
import zipfile
import zlib
from pathlib import Path

import duckdb
import openpyxl
import pytest
from tamis_engine.errors import FileRejected, SheetRequired
from tamis_engine.importer import Imported, import_file
from tamis_engine.readers import Limits

type Table = list[tuple[object, ...]]


def load(folder: Path, content: bytes | str, **options: object) -> tuple[Imported, Table]:
    path = folder / "source"
    path.write_bytes(content.encode() if isinstance(content, str) else content)
    return load_path(folder, path, **options)


def load_path(folder: Path, path: Path, **options: object) -> tuple[Imported, Table]:
    imported = import_file(path, folder, **options)  # type: ignore[arg-type]
    raw = str(folder / "raw.parquet")
    return imported, duckdb.execute("FROM read_parquet(?) ORDER BY n", [raw]).fetchall()


def workbook(folder: Path, sheets: dict[str, list[list[object]]]) -> Path:
    book = openpyxl.Workbook()
    book.remove(book.worksheets[0])
    for name, rows in sheets.items():
        sheet = book.create_sheet(name)
        for row in rows:
            sheet.append(row)
    path = folder / "classeur.xlsx"
    book.save(path)
    return path


def rejected(folder: Path, content: bytes | str | Path, **options: object) -> str:
    with pytest.raises(FileRejected) as error:
        if isinstance(content, Path):
            load_path(folder, content, **options)
        else:
            load(folder, content, **options)
    assert error.value.message
    assert not (folder / "normalized.csv").exists()
    return error.value.code


# --- Lecture fidèle ---


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1252", "utf-16"])
@pytest.mark.parametrize("delimiter", [",", ";", "\t", "|"])
def test_encodings_and_delimiters(tmp_path: Path, encoding: str, delimiter: str) -> None:
    text = "ville,prix\nBouaké,5\nGôh,7\n".replace(",", delimiter)
    imported, rows = load(tmp_path, text.encode(encoding))
    assert imported.columns == ("ville", "prix")
    assert imported.delimiter == delimiter
    assert rows == [(2, "Bouaké", "5"), (3, "Gôh", "7")]


def test_decimal_comma_is_not_the_delimiter(tmp_path: Path) -> None:
    imported, rows = load(tmp_path, "a;b;c\n1,5;2,5;3,5\n4,5;5,5;6,5\n")
    assert imported.delimiter == ";"
    assert rows[0] == (2, "1,5", "2,5", "3,5")


def test_text_is_kept_exactly(tmp_path: Path) -> None:
    tricky = [
        'deux\nlignes, avec "guillemets"',
        "a\r\nb",
        "\\",
        "'; DROP TABLE data; --",
        '"',
        "é€😀",
    ]
    body = "".join(f'{i},"{t.replace(chr(34), chr(34) * 2)}",01000\n' for i, t in enumerate(tricky))
    imported, rows = load(tmp_path, "id,texte,cp\n" + body)
    assert imported.rows == len(tricky)
    assert [row[2] for row in rows] == [t.replace("\r\n", "\n") for t in tricky]
    assert {row[3] for row in rows} == {"01000"}


def test_header_names(tmp_path: Path) -> None:
    imported, _ = load(tmp_path, 'Ville,ville,,"x"" ; DROP"\na,b,c,d\n')
    assert imported.columns == ("Ville", "ville (2)", "colonne_3", 'x" ; DROP')


def test_title_rows_are_skipped_and_reported(tmp_path: Path) -> None:
    imported, rows = load(tmp_path, "Rapport 2025,,\n,,\nville,2024,2025\nMan,1,2\nDaloa,3,4\n")
    assert imported.skipped_top_rows == 1
    assert imported.columns == ("ville", "2024", "2025")
    assert rows[0] == (4, "Man", "1", "2")


def test_missing_header_keeps_the_first_row(tmp_path: Path) -> None:
    imported, rows = load(tmp_path, "Man,12\nDaloa,15\n")
    assert not imported.header_found
    assert rows[0] == (1, "Man", "12")


def test_uneven_rows_lose_nothing(tmp_path: Path) -> None:
    lines = "".join(f"{i},x\n" for i in range(50))
    imported, rows = load(tmp_path, f"a,b\n{lines}seul\n1,2,en trop\n")
    assert imported.short_rows == 1
    assert [(o.row, o.values) for o in imported.overflow_rows] == [(53, ("en trop",))]
    assert rows[50] == (52, "seul", None)


def test_excel_values(tmp_path: Path) -> None:
    import datetime as dt

    path = workbook(tmp_path, {"Données": [
        ["code", "entier", "decimal", "date", "heure", "oui"],
        ["01000", 12, 0.1 + 0.2, dt.date(2025, 4, 3), dt.datetime(2025, 4, 3, 8, 30), True],
    ]})  # fmt: skip
    imported, rows = load_path(tmp_path, path)
    assert imported.sheet == "Données"
    assert rows == [(2, "01000", "12", "0.3", "2025-04-03", "2025-04-03 08:30:00", "true")]


def test_several_sheets_require_a_choice(tmp_path: Path) -> None:
    table: list[list[object]] = [["a", "b"], [1, 2]]
    path = workbook(tmp_path, {"Un": table, "Vide": [], "Deux": table})
    with pytest.raises(SheetRequired) as error:
        import_file(path, tmp_path)
    assert error.value.sheets == ["Un", "Deux"]
    assert load_path(tmp_path, path, sheet="Deux")[0].sheet == "Deux"
    assert rejected(tmp_path, path, sheet="Trois") == "unknown_sheet"


def test_same_file_gives_the_same_result(tmp_path: Path) -> None:
    path = Path(__file__).parents[2] / "datasets" / "notes.csv"
    results = []
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
        results.append(load_path(tmp_path / name, path))
    assert results[0] == results[1]


# --- Refus propres ---


@pytest.mark.parametrize(
    ("content", "code"),
    [
        (b"", "empty_file"),
        (b"  \n \n", "empty_file"),
        (b"\xef\xbb\xbf", "empty_file"),
        (b",,,\n,,,\n", "empty_file"),
        (b"ville,prix\n", "no_data"),
        (b"%PDF-1.7 ...", "unsupported"),
        (b"\x89PNG\r\n\x1a\n....", "unsupported"),
        (b"<html><table><tr><td>1</td></tr></table></html>", "unsupported"),
        (b"a,b\n\x00\x01\x02\x03,4\n", "unreadable"),
        (b"\x81\x8d\x8f,\x90\n1,2\n", "unreadable"),
        (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 600, "old_or_protected"),
        (b"PK\x03\x04 abime", "damaged"),
        (b'a,b\n1,"jamais ferme\n' + b"x" * 200_000, "malformed"),
        (b"c," * 299 + b"c\n" + b"x," * 299 + b"x\n", "too_many_columns"),
    ],
)  # fmt: skip
def test_bad_files(tmp_path: Path, content: bytes, code: str) -> None:
    assert rejected(tmp_path, content) == code


def test_size_limits(tmp_path: Path) -> None:
    assert rejected(tmp_path, "a,b\n1,2\n", limits=Limits(file_bytes=5)) == "too_large"
    assert rejected(tmp_path, "a,b\n1,2\n3,4\n", limits=Limits(cells=3)) == "too_many_cells"


def test_truncated_workbook(tmp_path: Path) -> None:
    path = workbook(tmp_path, {"A": [["a", "b"], [1, 2]]})
    path.write_bytes(path.read_bytes()[:-400])
    assert rejected(tmp_path, path) == "damaged"


def test_corrupted_workbook(tmp_path: Path) -> None:
    path = workbook(tmp_path, {"A": [["a", "b"], *([i, i] for i in range(500))]})
    content = bytearray(path.read_bytes())
    with zipfile.ZipFile(path) as archive:
        start = archive.getinfo("xl/worksheets/sheet1.xml").header_offset
    for i in range(start + 200, start + 230):
        content[i] ^= 0xFF
    path.write_bytes(content)
    assert rejected(tmp_path, path) == "damaged"


def test_control_characters_leave_the_column_names(tmp_path: Path) -> None:
    text = "\0=LIEN(1);prix\x1b[2J\n" + "a;1\n" * 1000
    imported, _ = load(tmp_path, text.encode("utf-16"))
    assert imported.columns == ("=LIEN(1)", "prix[2J")


def test_other_archive(tmp_path: Path) -> None:
    path = tmp_path / "autre.xlsx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", "<x/>")
    assert rejected(tmp_path, path) == "unsupported"


def _replace_sheet(path: Path, sheet: bytes) -> Path:
    target = path.with_name("piege.xlsx")
    with zipfile.ZipFile(path) as old, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as new:
        for name in old.namelist():
            new.writestr(name, sheet if "worksheets/sheet" in name else old.read(name))
    return target


def test_zip_bomb(tmp_path: Path) -> None:
    path = _replace_sheet(workbook(tmp_path, {"A": [["a"], [1]]}), b"<x>" + b" " * 120_000_000)
    assert path.stat().st_size < 200_000
    assert rejected(tmp_path, path) == "too_large_unzipped"


def test_zip_bomb_with_a_false_size(tmp_path: Path) -> None:
    path = _replace_sheet(workbook(tmp_path, {"A": [["a"], [1]]}), b"<x>" + b" " * 120_000_000)
    content = bytearray(path.read_bytes())
    size = struct.pack("<I", 120_000_003)
    assert content.count(size) == 2
    path.write_bytes(bytes(content).replace(size, struct.pack("<I", 500)))
    assert rejected(tmp_path, path) == "damaged"


@pytest.mark.parametrize("method", [zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA, zipfile.ZIP_ZSTANDARD])
def test_unusual_compression(tmp_path: Path, method: int) -> None:
    """Excel n'en écrit pas, et Python les ouvrirait d'un seul bloc en mémoire."""
    target = tmp_path / "piege.xlsx"
    source = workbook(tmp_path, {"A": [["a"], [1]]})
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, "w", method) as new:
        for name in old.namelist():
            new.writestr(name, old.read(name))
    assert rejected(tmp_path, target) == "damaged"


def test_a_false_size_with_the_right_checksum(tmp_path: Path) -> None:
    """La taille annoncée et sa somme de contrôle décrivent seulement le début du contenu."""
    sheet = b"<x>" + b" " * 120_000_000
    content = _replace_sheet(workbook(tmp_path, {"A": [["a"], [1]]}), sheet).read_bytes()
    for true, false in ((len(sheet), 500), (zlib.crc32(sheet), zlib.crc32(sheet[:500]))):
        content = content.replace(struct.pack("<I", true), struct.pack("<I", false))
    path = tmp_path / "faux.xlsx"
    path.write_bytes(content)
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None  # le contrôle habituel ne voit rien
    assert rejected(tmp_path, path) == "damaged"


@pytest.mark.parametrize("place", ["xl/ailleurs/feuille.bin", "XL/Feuille.XML"])
def test_far_cell_in_another_folder(tmp_path: Path, place: str) -> None:
    source = _sheet(tmp_path, '<row r="1048576"><c r="XFD1048576"><v>1</v></c></row>')
    for link in (f"/{place}", place.lower(), place[3:]):
        path = tmp_path / "deplace.xlsx"
        with zipfile.ZipFile(source) as old, zipfile.ZipFile(path, "w") as new:
            for name in old.namelist():
                content = old.read(name).replace(b"/xl/worksheets/sheet1.xml", link.encode())
                new.writestr(place if "worksheets/sheet" in name else name, content)
        assert rejected(tmp_path, path) == "too_large_unzipped"


def test_two_files_with_the_same_name(tmp_path: Path) -> None:
    path = workbook(tmp_path, {"A": [["a"], [1]]})
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr("XL/worksheets/Sheet1.xml", "<x/>")
    assert rejected(tmp_path, path) == "damaged"


def _sheet(folder: Path, rows: str, encoding: str = "UTF-8", sheets: int = 1) -> Path:
    names = [f"F{i}" for i in range(sheets)]
    sheet = (
        f'<?xml version="1.0" encoding="{encoding}"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
        f'<row r="1"><c r="A1"><v>1</v></c></row>{rows}</sheetData></worksheet>'
    ).encode(encoding)
    return _replace_sheet(workbook(folder, {name: [["a"], [1]] for name in names}), sheet)


@pytest.mark.parametrize(
    "far",
    [
        '<row r="1048576"><c r="XFD1048576"><v>1</v></c></row>',
        "<row r='1048576'><c s='0' r='XFD1048576' ><v>1</v></c></row>",
        '<row r="1048576"><c s=">" r="xfd1048576"><v>1</v></c></row>',
        '<row r="1048576"><c r="&#88;FD1048576"><is><t>a</t></is></c></row>',
        '<row r="1048576">' + "<c/>" * 200 + "<c><v>1</v></c></row>",
    ],
)
def test_far_cell(tmp_path: Path, far: str) -> None:
    for encoding in ("UTF-8", "UTF-16"):
        assert rejected(tmp_path, _sheet(tmp_path, far, encoding)) == "too_large_unzipped"


def test_too_many_empty_cells(tmp_path: Path) -> None:
    filled = '<row r="3"><c r="A3"><v>2</v></c></row>'
    path = _sheet(tmp_path, f'<row r="2">{"<c/>" * 4_000}</row>{filled}')
    assert import_file(path, tmp_path).rows == 2
    assert rejected(tmp_path, path, limits=Limits(cells=3_000)) == "too_large_unzipped"


def test_many_hollow_sheets(tmp_path: Path) -> None:
    """Chaque feuille passe seule ; ouvertes ensemble, elles rempliraient la mémoire."""
    rows = '<row r="4000"><c r="ZZ4000"><v>1</v></c></row>'
    imported = import_file(_sheet(tmp_path, rows.replace("ZZ", "CV")), tmp_path)
    assert imported.rows == 2
    assert rejected(tmp_path, _sheet(tmp_path, rows, sheets=6)) == "too_large_unzipped"


@pytest.mark.parametrize(
    "rows",
    [
        "<c " * 1_000_000,
        "<c " + 'r="A1" ' * 1_000_000,
        '<row r="2"><c r="ABCD1"><v>1</v></c></row>',
    ],
)
def test_malformed_sheet_is_refused_quickly(tmp_path: Path, rows: str) -> None:
    path, started = _sheet(tmp_path, rows), time.monotonic()
    assert rejected(tmp_path, path) == "damaged"
    assert time.monotonic() - started < 5


def test_styled_empty_cells_do_not_count(tmp_path: Path) -> None:
    rows = '<row r="2"><c r="A2"><v>2</v></c></row><row r="1048576"><c r="XFD1048576" s="1"/></row>'
    assert import_file(_sheet(tmp_path, rows), tmp_path).rows == 2


def test_document_type_is_refused(tmp_path: Path) -> None:
    trap = b'<!DOCTYPE x [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;">]><worksheet>&b;</worksheet>'
    path = _replace_sheet(workbook(tmp_path, {"A": [["a"], [1]]}), trap)
    assert rejected(tmp_path, path) == "damaged"


# --- LibreOffice ---


def _ods(folder: Path, rows: str, kind: str = "spreadsheet", **more: str) -> Path:
    path = folder / "classeur.ods"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("mimetype", f"application/vnd.oasis.opendocument.{kind}")
        archive.writestr(
            "content.xml",
            '<?xml version="1.0"?><office:document-content xmlns:office="o" xmlns:table="t"'
            ' xmlns:text="x"><office:body><office:spreadsheet><table:table table:name="F">'
            f"{rows}</table:table></office:spreadsheet></office:body></office:document-content>",
        )
        archive.writestr("META-INF/manifest.xml", '<m:manifest xmlns:m="m"/>')
        for name, content in more.items():
            archive.writestr(name.replace("_", "/") + ".xml", content)
    return path


def _calc(*cells: object, times: int = 1) -> str:
    def one(value: object) -> str:
        kind = f'float" office:value="{value}' if isinstance(value, int | float) else "string"
        return (
            f'<table:table-cell office:value-type="{kind}"><text:p>{value}</text:p>'
            "</table:table-cell>"
        )

    row = f'<table:table-row table:number-rows-repeated="{times}">'
    return row + "".join(map(one, cells)) + "</table:table-row>"


EMPTY = (
    '<table:table-row table:number-rows-repeated="1048000">'
    '<table:table-cell table:number-columns-repeated="16384"/></table:table-row>'
)


def test_calc_workbook(tmp_path: Path) -> None:
    """LibreOffice termine chaque feuille par un million de lignes vides."""
    rows = _calc("ville", "prix") + _calc("Gôh", 12.5) + _calc("Man", 3, times=2) + EMPTY
    imported, found = load_path(tmp_path, _ods(tmp_path, rows))
    assert (imported.file_format, imported.columns) == ("ods", ("ville", "prix"))
    assert found == [(2, "Gôh", "12.5"), (3, "Man", "3"), (4, "Man", "3")]


@pytest.mark.parametrize(
    "rows",
    [
        _calc("a") + EMPTY * 3 + _calc("loin"),
        _calc("a", times=900_000_000),
        "<table:table-row/>" * 3_000_001,
    ],
)
def test_calc_bombs(tmp_path: Path, rows: str) -> None:
    assert rejected(tmp_path, _ods(tmp_path, rows)) == "too_large_unzipped"


def test_calc_disguises(tmp_path: Path) -> None:
    rows = _calc("a") + _calc(1)
    assert rejected(tmp_path, _ods(tmp_path, rows, kind="text")) == "unsupported"
    # Deux classeurs dans la même archive : celui qui est ouvert pourrait ne pas être mesuré.
    assert rejected(tmp_path, _ods(tmp_path, rows, xl_workbook="<x/>")) == "damaged"
    assert rejected(tmp_path, _ods(tmp_path, '<a table:number-rows-repeated="x"')) == "damaged"


# --- JSON ---


@pytest.mark.parametrize(
    "text",
    [
        '[{"ville": "Gôh", "prix": 1.50}, {"ville": "Man", "stock": null, "prix": 3}]',
        '{"total": 2, "lignes": [{"ville": "Gôh", "prix": 1.50}, {"ville": "Man", "prix": 3}]}',
        '{"ville": "Gôh", "prix": 1.50}\n{"ville": "Man", "prix": 3}\n',
        '[["ville", "prix"], ["Gôh", 1.50], ["Man", 3]]',
    ],
)
def test_json_shapes(tmp_path: Path, text: str) -> None:
    """Les nombres restent tels qu'ils sont écrits."""
    imported, rows = load(tmp_path, text)
    assert imported.file_format == "json"
    assert imported.columns[:2] == ("ville", "prix")
    assert [row[:3] for row in rows] == [(2, "Gôh", "1.50"), (3, "Man", "3")]


def test_json_values(tmp_path: Path) -> None:
    text = '[{"client": {"nom": "Awa"}, "ok": true, "tags": ["a", "b"], "x": [1, {"y": 2}]}]'
    imported, rows = load(tmp_path, text)
    assert imported.columns == ("client.nom", "ok", "tags", "x")
    assert rows == [(2, "Awa", "true", "a, b", '["1", {"y": "2"}]')]


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ('[{"a": 1}, ', "malformed"),
        ("[" * 100_000, "malformed"),
        ('[{"a": 1}, 5]', "not_a_table"),
        ('{"a": [{"b": 1}], "c": [{"d": 1}]}', "not_a_table"),
        ("[" + "{}," * 1_000_001 + "{}]", "too_many_cells"),
        ("[{" + ",".join(f'"c{i}": 1' for i in range(201)) + "}]", "too_many_columns"),
        ("[{}]", "empty_file"),
    ],
)
def test_bad_json(tmp_path: Path, text: str, code: str) -> None:
    assert rejected(tmp_path, text) == code
