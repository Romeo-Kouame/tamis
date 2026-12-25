"""Ce que le nettoyage a changé : où étaient les problèmes, et ce que chaque ligne est devenue."""

# ruff: noqa: S608 (seuls des noms c0, c1… et des nombres entrent dans le SQL)
from pathlib import Path
from typing import Any

import duckdb

from tamis_engine.cleaning import Cleaned, CorrectionKind, Method, Status
from tamis_engine.diagnosis import IssueKind, quoted

BANDS = 60  # tranches de lignes, dans l'ordre du fichier

# La correction qui règle chaque problème. « duplicate_id » n'en a pas : il est seulement signalé.
FIXES = {
    IssueKind.WHITESPACE: "trim",
    IssueKind.WRONG_TYPE: "invalid",
    IssueKind.MIXED_UNIT: "units",
    IssueKind.OUTLIER: "outliers",
    IssueKind.VARIANT: "merge",
}


def impact(db: duckdb.DuckDBPyConnection, folder: Path, cleaned: Cleaned) -> dict[str, Any]:
    """Deux descriptions du nettoyage, comptées ligne par ligne.

    - « flow » : chaque ligne reçue est soit retirée, soit gardée ; gardée, elle est corrigée ou
      non, et complète ou non. Les parts s'additionnent toujours.
    - « map » : par colonne et par tranche du fichier, les cases vides et les cases à vérifier,
      avant puis après. Une valeur illisible que l'on vide devient une case vide : elle le dit.
    """
    raw, clean, issues, changes = (
        f"read_parquet('{quoted(folder / f'{name}.parquet')}')"
        for name in ("raw", "clean", "issues", "changes")
    )
    # Une ligne retirée n'est notée que par la correction qui l'a retirée.
    db.execute(
        "CREATE OR REPLACE TEMP TABLE placed AS SELECT n,"
        f" ((row_number() OVER (ORDER BY n) - 1) * {BANDS} // count(*) OVER ())::INTEGER AS band,"
        f" n IN (SELECT n FROM {clean}) AS kept,"
        f" n IN (SELECT n FROM {changes} WHERE col IS NOT NULL) AS corrected FROM {raw}"
    )
    width = len(cleaned.columns)
    empty = " OR ".join(f"c{i} IS NULL" for i in range(width))
    groups = db.execute(
        f"SELECT corrected, ({empty}) AS gap, count(*) FROM {clean} JOIN placed USING (n)"
        " GROUP BY 1, 2"
    ).fetchall()
    kept = {(corrected, gap): count for corrected, gap, count in groups}
    lines = [0] * BANDS
    removed = [0] * BANDS
    for band, total, left in db.execute(
        "SELECT band, count(*), count(*) FILTER (NOT kept) FROM placed GROUP BY 1"
    ).fetchall():
        lines[band], removed[band] = total, left

    # Avant : le diagnostic du fichier reçu.
    columns = {i: {key: [0] * BANDS for key in ("empty", "wrong", "empty_after", "wrong_after")}
               for i in range(width)}  # fmt: skip
    for i, band, gaps, wrong in db.execute(
        f"SELECT col, band, count(DISTINCT n) FILTER (kind = '{IssueKind.MISSING}'),"
        f" count(DISTINCT n) FILTER (kind <> '{IssueKind.MISSING}')"
        f" FROM {issues} JOIN placed USING (n) WHERE col IS NOT NULL GROUP BY 1, 2"
    ).fetchall():
        columns[i]["empty"][band], columns[i]["wrong"][band] = gaps, wrong
    # Après : les cases vides du fichier propre, et les problèmes que personne n'a réglés.
    counts = ", ".join(f"count(*) - count(c{i})" for i in range(width))
    for band, *gaps in db.execute(
        f"SELECT band, {counts} FROM {clean} JOIN placed USING (n) GROUP BY 1"
    ).fetchall():
        for i, count in enumerate(gaps):
            columns[i]["empty_after"][band] = count
    fixed = " ".join(f"WHEN '{kind}' THEN '{prefix}'" for kind, prefix in FIXES.items())
    converted = [i for i, ok in enumerate(cleaned.converted) if ok]
    same_format = f"kind = '{IssueKind.DATE_FORMAT}' AND list_contains({converted}, col)"
    for i, band, count in db.execute(
        f"WITH open AS (SELECT * FROM {issues} WHERE kind <> '{IssueKind.MISSING}'"
        f" AND col IS NOT NULL AND NOT ({same_format})),"
        f" done AS (SELECT DISTINCT n, col, split_part(correction, '-', 1) AS fix FROM {changes})"
        " SELECT open.col, band, count(DISTINCT open.n) FROM open JOIN placed USING (n)"
        " LEFT JOIN done ON done.n = open.n AND done.col = open.col"
        f" AND done.fix = CASE kind {fixed} END"
        " WHERE kept AND done.n IS NULL GROUP BY 1, 2"
    ).fetchall():
        columns[i]["wrong_after"][band] = count

    return {
        "flow": {
            "received": sum(lines),
            "removed": [
                {"id": entry.id, "title": entry.title, "count": entry.count}
                for entry in cleaned.journal
                if entry.status is Status.APPLIED and entry.count
                and (entry.kind is CorrectionKind.DUPLICATES or entry.method is Method.REMOVE_ROW)
            ],
            "kept": [
                {"corrected": done, "complete": not gap, "count": kept.get((done, gap), 0)}
                for done in (True, False) for gap in (False, True)
            ],
        },
        "map": {
            # Un petit fichier a moins de lignes que de tranches.
            "lines": [count for count in lines if count],
            "removed": [removed[b] for b in range(BANDS) if lines[b]],
            "columns": [
                {"id": f"c{i}", "name": cleaned.columns[i].name,
                 **{key: [values[b] for b in range(BANDS) if lines[b]]
                    for key, values in column.items()}}
                for i, column in columns.items()
                if any(map(any, column.values()))
            ],
        },
    }  # fmt: skip
