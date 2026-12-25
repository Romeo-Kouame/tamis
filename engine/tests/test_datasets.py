"""Critère de l'étape 2 : au moins 90 % des erreurs placées dans les jeux fictifs sont trouvées."""

import json
from collections import Counter
from pathlib import Path

import duckdb
import pytest
from tamis_engine.diagnosis import diagnose
from tamis_engine.importer import import_file

DATASETS = Path(__file__).parents[2] / "datasets"
FILES = ["ventes.csv", "consultations.xlsx", "notes.csv", "recoltes.csv", "livraisons.csv"]
type Error = tuple[str, str | None, int]


@pytest.mark.parametrize("name", FILES)
def test_known_errors(name: str, tmp_path: Path) -> None:
    expected = json.loads((DATASETS / "attendus" / name).with_suffix(".json").read_text("utf-8"))
    imported = import_file(DATASETS / name, tmp_path)
    diagnosis = diagnose(tmp_path, imported.columns)

    found: set[Error] = {
        (kind, None if column is None else imported.columns[column], row)
        for kind, column, row in duckdb.execute(
            "SELECT kind, col, n FROM read_parquet(?)", [str(tmp_path / "issues.parquet")]
        ).fetchall()
    }
    placed: set[Error] = {(kind, column, row) for kind, column, row in expected["erreurs"]}
    missed, extra = placed - found, found - placed
    print(f"\n{name} : {len(placed) - len(missed)}/{len(placed)} trouvées, {len(extra)} en trop")
    print("  manquées :", dict(Counter(e[:2] for e in missed)))
    print("  en trop  :", dict(Counter(e[:2] for e in extra)))
    print(" ", diagnosis.quality)

    assert {c.name: c.type.value for c in diagnosis.columns} == expected["types"]
    assert [c.name for c in diagnosis.columns if c.sensitive] == expected["sensibles"]
    assert len(missed) <= 0.1 * len(placed), sorted(missed, key=str)
    assert len(extra) <= 0.1 * len(found), sorted(extra, key=str)
