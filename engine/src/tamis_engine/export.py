"""Exports (F8) : données nettoyées avec leurs vrais noms de colonnes, et résultat en JSON."""

# ruff: noqa: S608 (les noms de colonnes, seuls venus du fichier, sont protégés par _name)
import json
import shutil
from pathlib import Path
from typing import Any

import duckdb

from tamis_engine.analysis import Analysis, Finding, Measure
from tamis_engine.cleaning import Cleaned
from tamis_engine.columns import ColumnType
from tamis_engine.decisions import Conclusion
from tamis_engine.diagnosis import quoted

ENGINE_VERSION = "0.1.0"


def _name(text: str) -> str:
    return '"' + text.replace("\x00", "").replace('"', '""') + '"'


def _safe(text: str) -> str:
    """Un tableur exécuterait une cellule qui commence ainsi : l'apostrophe la garde en texte."""
    # « -5 kg » et « +33 (0)1… » restent tels quels ; « +1+LIEN (…) » et « -1+cmd|… » non.
    risky = (
        f"regexp_matches({text}, '^([=@\\t\\r]|[+-][^\\d\\s.,]"
        "|[+-].*([|!]|[\\pL\\d._]\\(|\\pL[\\pL\\d._]*\\s+\\())', 's')"
    )
    return f"CASE WHEN {risky} THEN '''' || {text} ELSE {text} END"


def export_data(db: duckdb.DuckDBPyConnection, folder: Path, cleaned: Cleaned) -> None:
    """export.parquet pour les programmes, clean.csv pour Excel en français.

    « db » doit avoir la vue « clean ».
    """
    names = [_name(column.name) for column in cleaned.columns]
    plain = ", ".join(f"c{i} AS {name}" for i, name in enumerate(names))
    db.execute(
        f"COPY (SELECT {plain} FROM clean ORDER BY n) TO '{quoted(folder / 'export.parquet')}'"
        " (FORMAT parquet, COMPRESSION zstd)"
    )
    cells = []
    for column, converted, name in zip(cleaned.columns, cleaned.converted, names, strict=True):
        text = f"{column.id}::VARCHAR"
        if converted and column.type is ColumnType.NUMBER:
            text = f"replace({text}, '.', ',')"
        elif converted and column.type is ColumnType.BOOLEAN:
            text = f"CASE WHEN {column.id} THEN 'Oui' WHEN NOT {column.id} THEN 'Non' END"
        elif not converted:
            text = _safe(text)
        if column.name[:1] in "=@+-\t\r":
            name = _name("'" + column.name)
        cells.append(f"{text} AS {name}")
    body = folder / "tmp" / "body.csv"
    body.parent.mkdir(exist_ok=True)
    db.execute(
        f"COPY (SELECT {', '.join(cells)} FROM clean ORDER BY n) TO '{quoted(body)}'"
        " (FORMAT csv, HEADER, DELIMITER ';')"
    )
    with (folder / "clean.csv").open("wb") as target, body.open("rb") as source:
        target.write(b"\xef\xbb\xbf")  # sans cette marque, Excel abîme les accents
        shutil.copyfileobj(source, target)
    body.unlink()


def _measure(m: Measure | None) -> dict[str, Any] | None:
    if m is None:
        return None
    return {"id": m.id, "label": m.label, "role": m.role, "unit": m.unit, "value": m.value}


def _finding(f: Finding) -> dict[str, Any]:
    return {
        "id": f.id,
        "kind": f.kind,
        "measure": _measure(f.measure),
        "other": _measure(f.other),
        "dimension": f.dimension and {"id": f.dimension.id, "label": f.dimension.label},
        "segment": f.segment,
        "period": f.period,
        "figures": f.figures,
        "effect": f.effect,
        "q": f.q,
    }


def result_document(
    *,
    name: str,
    sha256: str,
    assembled: dict[str, Any] | None,
    objective: str,
    cleaned: Cleaned,
    analysis: Analysis,
    conclusion: Conclusion,
    dashboard: dict[str, Any],
    cleaning: dict[str, Any],
) -> dict[str, Any]:
    pending = sum(entry.status == "not_answered" for entry in cleaned.journal)
    return {
        "version": 1,
        "engine": ENGINE_VERSION,
        "source": {"name": name, "sha256": sha256, "assembled": assembled},
        "objective": objective,
        "rows": cleaned.rows,
        "columns": [
            {
                "id": c.id, "name": c.name, "type": c.type, "unit": c.unit,
                "sensitive": c.sensitive, "converted": converted, "formula": c.formula,
                "total": c.additive if c.formula else None,
            }
            for c, converted in zip(cleaned.columns, cleaned.converted, strict=True)
        ],
        "quality": {"before": cleaned.quality_before, "after": cleaned.quality_after},
        "corrections": {"pending": pending, "journal": cleaned.journal},
        "cleaning": cleaning,
        "decisions": conclusion.decisions,
        "message": conclusion.message,
        "answer": conclusion.answer,
        "texts": "ai" if conclusion.explained else "standard",
        "findings": [_finding(f) for f in analysis.findings],
        "tests": analysis.tests,
        "statistics": analysis.summaries,
        "skipped": analysis.skipped,
        "dashboard": dashboard,
    }  # fmt: skip


def write_json(path: Path, content: Any) -> None:
    def default(value: Any) -> Any:
        if hasattr(value, "__dataclass_fields__"):
            return {name: getattr(value, name) for name in value.__dataclass_fields__}
        raise TypeError(type(value).__name__)

    text = json.dumps(
        content, default=default, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )
    path.write_text(text, encoding="utf-8", newline="\n")
