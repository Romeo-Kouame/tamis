"""Enchaînement complet, étape par étape, pour la commande locale et l'API."""

# ruff: noqa: S608 (seuls des noms c0, c1… entrent dans le SQL)
import json
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

from tamis_engine.analysis import Analysis, analyze
from tamis_engine.assembly import Choice, Part, assemble
from tamis_engine.cleaning import Correction, Decision, clean, propose
from tamis_engine.columns import TypeChoice
from tamis_engine.cube import build_cube, dashboard
from tamis_engine.database import connect
from tamis_engine.decisions import Conclusion, decide
from tamis_engine.diagnosis import Diagnosis, diagnose, load_tidy
from tamis_engine.export import export_data, result_document, write_json
from tamis_engine.followup import baseline, expected
from tamis_engine.forecast import add_forecasts
from tamis_engine.formula import Computed, add_computed
from tamis_engine.impact import impact
from tamis_engine.importer import Imported, OverflowRow, import_file
from tamis_engine.insight import add_insights
from tamis_engine.report import write_report
from tamis_engine.slides import write_slides
from tamis_engine.tracks import build_tracks


def silent(step: str) -> None:
    """Suivi par défaut : rien.

    Étapes annoncées : import, diagnose, propose, clean, analyze, decide, export.
    """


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
    *,
    parts: Sequence[Part] = (),
    assembly: Choice | None = None,
    automatic: bool = False,
    sensitive: Collection[int] | None = None,
    progress: Callable[[str], None] = silent,
) -> Prepared:
    """Import, diagnostic et corrections proposées. Rien n'est encore modifié.

    Si le dossier contient déjà l'import du même fichier, il est réutilisé. « parts » : plusieurs
    tableaux à réunir, à la place de « path ».
    """
    progress("import")
    imported = load_import(folder)
    if imported is None:
        imported = (
            assemble(parts, folder, assembly, automatic=automatic)
            if len(parts) > 1
            else import_file(path, folder, sheet=sheet)
        )
        write_json(folder / "import.json", imported)
    progress("diagnose")
    diagnosis = diagnose(folder, imported.columns, choices, sensitive=sensitive)
    progress("propose")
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


def load_import(folder: Path) -> Imported | None:
    try:
        saved = json.loads((folder / "import.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    overflow = tuple(OverflowRow(r["row"], tuple(r["values"])) for r in saved["overflow_rows"])
    return Imported(**{**saved, "columns": tuple(saved["columns"]), "overflow_rows": overflow})


def preview(folder: Path, imported: Imported, diagnosis: Diagnosis) -> dict[str, Any]:
    """Types détectés et premières lignes, telles qu'elles sont dans le fichier."""
    with connect(folder / "tmp") as db:
        rows = db.execute(
            "SELECT * FROM read_parquet(?) ORDER BY n LIMIT 20", [str(folder / "raw.parquet")]
        ).fetchall()
        load_tidy(db, folder / "raw.parquet", len(diagnosis.columns))
        readable = [
            db.execute(
                f"SELECT count({c.id}) FILTER (is_comma(bare({c.id})) OR is_point(bare({c.id}))),"
                f" count(coalesce(read_date({c.id}, false), read_date({c.id}, true))),"
                f" count(read_flag({c.id})) FROM data"
            ).fetchall()[0]
            for c in diagnosis.columns
        ]
    return {
        "version": 1,
        "rows": diagnosis.rows,
        "format": imported.file_format,
        "sheet": imported.sheet,
        "assembled": imported.assembled,
        "columns": [
            {
                "index": c.index, "name": c.name, "type": c.type, "filled": c.filled,
                "distinct": c.distinct, "unit": c.unit, "ambiguous": c.ambiguous,
                "sensitive": c.sensitive, "decimal": c.decimal, "month_first": c.month_first,
                # Valeurs que chaque type saurait lire, pour prévenir avant un changement.
                "readable": dict(zip(("number", "date", "boolean"), counts, strict=True)),
            }
            for c, counts in zip(diagnosis.columns, readable, strict=True)
        ],
        "sample": [{"row": row[0], "cells": row[1:]} for row in rows],
    }  # fmt: skip


def _followable(tracks: dict[str, Any], conclusion: Conclusion) -> Conclusion:
    def direction(target: dict[str, Any] | None) -> int | None:
        return expected(target) if target else None

    return replace(conclusion, decisions=tuple(
        replace(d, follow=direction(baseline(tracks, asdict(d.filter))))
        for d in conclusion.decisions
    ))  # fmt: skip


def complete(
    folder: Path,
    prepared: Prepared,
    answers: Mapping[str, Decision] | None,
    *,
    name: str,
    objective: str = "",
    computed: Sequence[Computed] = (),
    progress: Callable[[str], None] = silent,
    explain: Callable[[Analysis, Conclusion], Conclusion] | None = None,
) -> dict[str, Any]:
    """Nettoyage, analyse, décisions et exports. answers=None : mode automatique.

    explain peut réécrire les textes des décisions. Il passe en dernier : les chiffres et le
    tableau de bord sont déjà calculés.
    """
    progress("clean")
    received = cleaned = clean(folder, prepared.diagnosis, prepared.corrections, answers)
    if computed:
        cleaned = add_computed(folder, received, computed)
    with connect(folder / "tmp") as db:
        progress("analyze")
        analysis = analyze(db, folder, cleaned, objective)
        progress("decide")
        conclusion = decide(analysis, cleaned.quality_after.score, objective)
        cube = build_cube(db, analysis, conclusion)
        charts = dashboard(db, analysis, cube)
        changed = impact(db, folder, received)
        add_insights(db, folder, cleaned, analysis, cube)
        add_forecasts(db, analysis, cube)
        tracks = build_tracks(db, analysis)
        conclusion = _followable(tracks, conclusion)
        if explain:
            conclusion = explain(analysis, conclusion)
        progress("export")
        export_data(db, folder, cleaned)
    result = result_document(
        name=name,
        sha256=prepared.imported.sha256,
        assembled=prepared.imported.assembled,
        objective=objective,
        cleaned=cleaned,
        analysis=analysis,
        conclusion=conclusion,
        dashboard=charts,
        cleaning=changed,
    )
    write_json(folder / "result.json", result)
    write_json(folder / "cube.json", cube)
    write_json(folder / "tracks.json", tracks)
    write_report(folder / "report.pdf", result, cube)
    write_slides(folder / "slides.pptx", result, cube)
    return result
