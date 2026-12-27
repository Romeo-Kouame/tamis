"""Colonnes calculées : vérifier une formule avant de l'utiliser, avec quelques résultats."""

import json
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import APIRouter
from tamis_engine.columns import Column, ColumnType
from tamis_engine.database import connect
from tamis_engine.formula import (
    Computed,
    FormulaError,
    compile_formula,
    new_column,
    with_value,
)
from tamis_engine.sql import MACROS

from tamis_api.access import Anyone, Shared
from tamis_api.errors import ApiError, invalid, not_found
from tamis_api.schemas import CheckedFormula, ComputedColumn, FormulaCheck
from tamis_api.storage import read

MEMORY = "64MB"
router = APIRouter(tags=["Analyses"])


def computed_of(asked: Sequence[ComputedColumn]) -> list[Computed]:
    return [Computed(one.name, one.formula, one.total) for one in asked]


def columns_of(preview: Mapping[str, Any], types: Mapping[str, str]) -> list[Column]:
    """Les colonnes du fichier, avec les types que le client a changés."""
    return [
        Column(
            index=c["index"],
            name=c["name"],
            type=ColumnType(types.get(c["name"], c["type"])),
            filled=c["filled"],
            distinct=c["distinct"],
            decimal=c.get("decimal") or ".",
            month_first=bool(c.get("month_first")),
            unit=c["unit"],
            sensitive=c["sensitive"],
        )
        for c in preview["columns"]
    ]


def check_formulas(columns: list[Column], asked: Sequence[ComputedColumn]) -> None:
    """Refuse la première formule qui ne convient pas, avec sa raison."""
    known = list(columns)
    for place, one in enumerate(computed_of(asked)):
        try:
            found = compile_formula(one.formula, known, [True] * len(known))
            known.append(new_column(one, found, known))
        except FormulaError as error:
            raise invalid(f"computed.{place}", error.message) from None


@router.post("/jobs/{job_id}/formulas", summary="Essayer des colonnes calculées")
def try_formulas(
    job_id: UUID, asked: FormulaCheck, client: Anyone, shared: Shared
) -> list[CheckedFormula]:
    """Rien n'est enregistré. Les exemples viennent des premières lignes du fichier reçu."""
    with shared.database.client(client.id) as db:
        row = db.execute(
            "SELECT status, waiting_for, (files_deleted_at IS NOT NULL"
            " OR coalesce(expires_at <= now(), false)) AS gone,"
            " (SELECT answer -> 'columns' FROM job_reviews"
            "  WHERE job_id = jobs.id AND kind = 'types') AS types FROM jobs WHERE id = %s",
            [job_id],
        ).fetchone()
    if row is None:
        raise not_found()
    if row["gone"]:
        raise ApiError(410, "expired", "Les fichiers de cette analyse ont été supprimés.")
    if row["status"] != "completed" and row["waiting_for"] != "types":
        raise ApiError(409, "wrong_state", "Cette analyse n'attend pas de colonne calculée.")
    preview = json.loads(read(shared.storage, job_id, "preview.json"))
    # Sur une analyse terminée, les types déjà validés comptent sans être renvoyés.
    columns = columns_of(preview, (row["types"] or {}) | asked.columns)
    names = {c.name for c in columns}
    if unknown := asked.columns.keys() - names:
        raise invalid(f"columns.{min(unknown)[:100]}", "Cette colonne n'existe pas.")
    return _tried(columns, preview["sample"], computed_of(asked.computed))


def _tried(
    columns: list[Column], sample: list[dict[str, Any]], wanted: list[Computed]
) -> list[CheckedFormula]:
    result: list[CheckedFormula] = []
    with (
        tempfile.TemporaryDirectory(prefix="tamis-formule-") as root,
        connect(Path(root), MEMORY) as db,
    ):
        db.execute(MACROS)
        cells = ", ".join(f"{c.id} VARCHAR" for c in columns)
        db.execute(f"CREATE TABLE raw (n BIGINT, {cells})")
        holes = ", ".join("?" * (len(columns) + 1))
        for line in sample:
            db.execute(f"INSERT INTO raw VALUES ({holes})", [line["row"], *line["cells"]])  # noqa: S608
        tidied = ", ".join(f"tidy({c.id}) AS {c.id}" for c in columns)
        typed = ", ".join(f"{c.value_sql} AS {c.id}" for c in columns)
        db.execute(
            f"CREATE TABLE t AS SELECT n, {typed} FROM (SELECT n, {tidied} FROM raw)"  # noqa: S608
        )
        known = list(columns)
        for one in wanted:
            try:
                found = compile_formula(one.formula, known, [True] * len(known))
                column = new_column(one, found, known)
                db.execute(f"CREATE OR REPLACE TABLE t AS {with_value(found, column.id, 't')}")
            except FormulaError as error:
                message, at = error.message, error.at
                result.append(CheckedFormula(name=one.name, message=message, at=at))
                break  # les suivantes peuvent dépendre d'elle
            known.append(column)
            rows = db.execute(f"SELECT n, {column.id} FROM t ORDER BY n LIMIT 5").fetchall()  # noqa: S608
            result.append(
                CheckedFormula(
                    name=column.name,
                    kind=column.type.value,
                    total=column.additive,
                    unit=column.unit,
                    examples=[[row, value] for row, value in rows],
                )
            )
    return result
