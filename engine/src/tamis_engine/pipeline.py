"""Enchaînement complet, étape par étape, pour la commande locale et l'API."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb

from tamis_engine.analysis import analyze
from tamis_engine.cleaning import Correction, Decision, clean, propose
from tamis_engine.columns import TypeChoice
from tamis_engine.cube import build_cube, dashboard
from tamis_engine.database import connect
from tamis_engine.decisions import decide
from tamis_engine.diagnosis import Diagnosis, diagnose
from tamis_engine.export import export_data, result_document, write_json
from tamis_engine.importer import Imported, import_file
from tamis_engine.report import write_report

EXPORTS = {
    "clean.csv": "donnees-propres.csv",
    "export.parquet": "donnees-propres.parquet",
    "report.pdf": "rapport.pdf",
    "journal.json": "journal.json",
    "result.json": "resultat.json",
    "cube.json": "tableau-de-bord.json",
}


@dataclass(frozen=True)
class Prepared:
    imported: Imported
    diagnosis: Diagnosis
    corrections: list[Correction]


def prepare(
    path: Path,
    folder: Path,
    sheet: str | None = None,
    choices: Mapping[int, TypeChoice] | None = None,
) -> Prepared:
    """Import, diagnostic et corrections proposées. Rien n'est encore modifié."""
    imported = import_file(path, folder, sheet=sheet)
    diagnosis = diagnose(folder, imported.columns, choices)
    corrections = propose(folder, diagnosis)
    write_json(folder / "preview.json", preview(folder, imported, diagnosis))
    write_json(
        folder / "corrections.json",
        {
            "version": 1,
            "quality": diagnosis.quality,
            "corrections": [{**vars(c), "safe": c.safe} for c in corrections],
        },
    )
    return Prepared(imported, diagnosis, corrections)


def preview(folder: Path, imported: Imported, diagnosis: Diagnosis) -> dict[str, Any]:
    """Types détectés et premières lignes, telles qu'elles sont dans le fichier."""
    with duckdb.connect() as db:
        rows = db.execute(
            "SELECT * FROM read_parquet(?) ORDER BY n LIMIT 20", [str(folder / "raw.parquet")]
        ).fetchall()
    return {
        "version": 1,
        "rows": diagnosis.rows,
        "format": imported.file_format,
        "sheet": imported.sheet,
        "columns": [
            {
                "index": c.index, "name": c.name, "type": c.type, "filled": c.filled,
                "distinct": c.distinct, "unit": c.unit, "ambiguous": c.ambiguous,
                "sensitive": c.sensitive,
            }
            for c in diagnosis.columns
        ],
        "sample": [{"row": row[0], "cells": row[1:]} for row in rows],
    }  # fmt: skip


def complete(
    folder: Path,
    prepared: Prepared,
    answers: Mapping[str, Decision] | None,
    *,
    name: str,
    objective: str = "",
) -> dict[str, Any]:
    """Nettoyage, analyse, décisions et exports. answers=None : mode automatique."""
    cleaned = clean(folder, prepared.diagnosis, prepared.corrections, answers)
    with connect(folder / "tmp") as db:
        analysis = analyze(db, folder, cleaned, objective)
        conclusion = decide(analysis, cleaned.quality_after.score, objective)
        cube = build_cube(db, analysis, conclusion)
        charts = dashboard(db, analysis, cube)
        export_data(db, folder, cleaned)
    result = result_document(
        name=name,
        sha256=prepared.imported.sha256,
        objective=objective,
        cleaned=cleaned,
        analysis=analysis,
        conclusion=conclusion,
        dashboard=charts,
    )
    write_json(folder / "result.json", result)
    write_json(folder / "cube.json", cube)
    write_report(folder / "report.pdf", result, cube)
    return result
