"""Choix de nettoyage retenus, pour ne pas répondre deux fois aux mêmes questions.

Ils préremplissent les réponses du fichier suivant ; le client valide toujours lui-même. Seuls des
noms de colonnes et des réponses vont en base. Une fusion cite des valeurs : elle devient une
empreinte.
"""

import json
from typing import Any
from uuid import UUID

from fastapi import APIRouter
from tamis_engine.cleaning import CorrectionKind
from tamis_engine.columns import plain_name
from tamis_engine.formula import FormulaError, compile_formula, new_column

from tamis_api.access import Anyone, Services, Shared
from tamis_api.database import Connection
from tamis_api.errors import ApiError, not_found
from tamis_api.formulas import columns_of, computed_of
from tamis_api.schemas import (
    ComputedColumn,
    CorrectionAnswer,
    CorrectionsAnswer,
    Recipe,
    TypesAnswer,
)
from tamis_api.security import hash_address
from tamis_api.storage import read

ALIKE = 0.7  # part des colonnes en commun à partir de laquelle deux fichiers ont le même modèle
MAX_RECIPES = 20  # par client ; la plus ancienne laisse sa place
EXAMPLES = 5  # montrés par correction : à ce nombre, il peut en exister d'autres
router = APIRouter(tags=["Analyses"])


def _columns(shared: Services, job: UUID) -> list[dict[str, Any]]:
    columns: list[dict[str, Any]] = json.loads(read(shared.storage, job, "preview.json"))["columns"]
    return columns


def _questions(shared: Services, job: UUID) -> list[dict[str, Any]]:
    proposed = json.loads(read(shared.storage, job, "corrections.json"))["corrections"]
    return [c for c in proposed if not c["safe"]]


def _key(shared: Services, question: dict[str, Any], names: dict[int, str]) -> str | None:
    """Ce qui rend deux questions identiques d'un fichier à l'autre. None : la reposer."""
    parts = [question["kind"], names.get(question["column"], "")]
    if question["kind"] == CorrectionKind.MERGE:
        if question["target"] is None or len(question["examples"]) >= EXAMPLES:
            return None
        written = sorted({str(e["value"]) for e in question["examples"]})
        content = json.dumps([question["target"], *written])
        parts.append(hash_address(content, shared.settings.ip_hash_secret).hex())
    return json.dumps(parts)


def remember(
    shared: Services, client: UUID, job: UUID, file: str, answer: TypesAnswer | CorrectionsAnswer
) -> None:
    columns = _columns(shared, job)
    plain = {plain_name(c["name"]) for c in columns}
    if isinstance(answer, TypesAnswer):
        part, content = "types", json.dumps(answer.model_dump(exclude={"kind", "remember"}))
    else:
        names = {c["index"]: plain_name(c["name"]) for c in columns}
        kept = [
            {"key": key, **answer.corrections[question["id"]].model_dump()}
            for question in _questions(shared, job)
            if (key := _key(shared, question, names))
        ]
        part, content = "corrections", json.dumps(kept)
    with shared.database.client(client) as db:
        # Un seul modèle par famille de fichiers, même si une colonne s'ajoute en route. Il garde le
        # nom du fichier dont viennent ses corrections.
        if known := _closest(db, plain):
            name = file if part == "corrections" else known["file_name"]
            db.execute(
                f"UPDATE recipes SET file_name = %s, columns = %s, {part} = %s,"  # noqa: S608
                " updated_at = now() WHERE id = %s",
                [name, sorted(plain), content, known["id"]],
            )
            return
        db.execute(
            f"INSERT INTO recipes (client_id, file_name, columns, {part})"  # noqa: S608
            " VALUES (%s, %s, %s, %s)",
            [client, file, sorted(plain), content],
        )
        db.execute(
            "DELETE FROM recipes WHERE id IN"
            " (SELECT id FROM recipes ORDER BY updated_at DESC, id OFFSET %s)",
            [MAX_RECIPES],
        )


def _closest(db: Connection, plain: set[str]) -> dict[str, Any] | None:
    """Le modèle qui partage le plus de colonnes ; à égalité, le plus récent."""
    rows = db.execute(
        "SELECT id, file_name, columns, types, corrections, updated_at FROM recipes"
        " ORDER BY updated_at DESC"
    ).fetchall()

    def shared_part(row: dict[str, Any]) -> float:
        known = set(row["columns"])
        return len(known & plain) / max(1, len(known | plain))

    best = max(rows, key=shared_part, default=None)
    return best if best and shared_part(best) >= ALIKE else None


@router.get("/jobs/{job_id}/recipe", summary="Choix retenus d'un fichier semblable")
def get_recipe(job_id: UUID, client: Anyone, shared: Shared) -> Recipe | None:
    """Réponses à proposer pour la validation en cours. `null` : aucun fichier semblable."""
    with shared.database.client(client.id) as db:
        row = db.execute(
            "SELECT waiting_for, coalesce(expires_at <= now(), false) AS gone FROM jobs"
            " WHERE id = %s",
            [job_id],
        ).fetchone()
        if row is None:
            raise not_found()
        if row["gone"] or row["waiting_for"] not in ("types", "corrections"):
            raise ApiError(409, "wrong_state", "Cette analyse n'attend pas de validation.")
        columns = _columns(shared, job_id)
        names = {c["index"]: plain_name(c["name"]) for c in columns}
        found = _closest(db, set(names.values()))
    if found is None:
        return None
    recipe = Recipe(id=found["id"], file_name=found["file_name"], updated_at=found["updated_at"])
    if row["waiting_for"] == "types":
        types = {plain_name(n): t for n, t in found["types"].get("columns", {}).items()}
        marked = {plain_name(n) for n in found["types"].get("sensitive") or []}
        for column in columns:
            name = plain_name(column["name"])
            if types.get(name, column["type"]) != column["type"] != "empty":
                recipe.columns[column["name"]] = types[name]
            if name in marked and not column["sensitive"]:
                recipe.sensitive.append(column["name"])
        recipe.computed = _usable(columns, recipe, found["types"].get("computed") or [])
    else:
        known = {answer["key"]: answer for answer in found["corrections"]}
        for question in _questions(shared, job_id):
            answer = known.get(_key(shared, question, names) or "")
            methods = [option["method"] for option in question["options"]]
            if answer and (answer["method"] is None or answer["method"] in methods):
                recipe.corrections[question["id"]] = CorrectionAnswer(
                    accept=answer["accept"], method=answer["method"]
                )
    return recipe


def _usable(
    columns: list[dict[str, Any]], recipe: Recipe, kept: list[dict[str, Any]]
) -> list[ComputedColumn]:
    """Les formules déjà écrites qui conviennent encore : mêmes noms, mêmes types."""
    known, usable = columns_of({"columns": columns}, recipe.columns), []
    for content in kept:
        asked = ComputedColumn.model_validate(content)
        one = computed_of([asked])[0]
        try:
            found = compile_formula(one.formula, known, [True] * len(known))
            known.append(new_column(one, found, known))
        except FormulaError:
            continue
        usable.append(asked)
    return usable


@router.delete("/recipes/{recipe_id}", status_code=204, summary="Oublier des choix retenus")
def delete_recipe(recipe_id: UUID, client: Anyone, shared: Shared) -> None:
    with shared.database.client(client.id) as db:
        if not db.execute("DELETE FROM recipes WHERE id = %s", [recipe_id]).rowcount:
            raise not_found()
