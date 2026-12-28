"""Traitement d'une tâche, dans un processus séparé : python -m tamis_api.process DOSSIER.

Il ne reçoit aucun secret et ne connaît ni la base ni le bucket : un fichier piégé n'y trouverait
rien. Il lit task.json et source, écrit ses résultats dans le dossier, puis outcome.json.
Pour l'IA, il écrit question.json et attend que le serveur, qui a la clé, ait posé la question.
"""

import json
import logging
import sys
from contextlib import suppress
from pathlib import Path
from typing import Any

from tamis_engine.analysis import Analysis
from tamis_engine.assembly import AssemblyRequired, Choice, Part
from tamis_engine.cleaning import Decision, InvalidDecisions, Method
from tamis_engine.columns import ColumnType, TypeChoice
from tamis_engine.decisions import Conclusion
from tamis_engine.errors import FileRejected, SheetRequired
from tamis_engine.export import ENGINE_VERSION, write_json
from tamis_engine.formula import Computed, FormulaError
from tamis_engine.pipeline import Prepared, complete, prepare

from tamis_api.explain import Explanation, visible_columns
from tamis_api.logs import log_failure, setup


def progress(step: str) -> None:
    print(f"step {step}", flush=True)


def run(folder: Path) -> dict[str, Any]:
    task = json.loads((folder / "task.json").read_text(encoding="utf-8"))
    review = task["mode"] == "review"
    try:
        prepared = _prepare(folder, task)
        if review and task["types"] is None:
            return {"waiting_for": "types"} | _facts(prepared)
        if review and task["corrections"] is None:
            return {"waiting_for": "corrections"} | _facts(prepared)
        answers = {
            id_: Decision(a["accept"], Method(a["method"]) if a.get("method") else None)
            for id_, a in (task["corrections"] or {}).items()
        }
        result = complete(
            folder,
            prepared,
            answers if review else None,
            name=task["name"],
            objective=task["objective"],
            computed=[Computed(**one) for one in (task["types"] or {}).get("computed", [])],
            progress=progress,
            explain=lambda analysis, conclusion: _explain(
                folder, task, prepared, analysis, conclusion
            ),
        )
    except SheetRequired as question:
        write_json(folder / "preview.json", {"version": 1, "sheets": question.sheets})
        return {"waiting_for": "sheet"}
    except AssemblyRequired as question:
        write_json(folder / "preview.json", {"version": 1, "assembly": question.plan})
        return {"waiting_for": "assembly"}
    except FormulaError as error:
        return {"error": {"code": "formula", "message": error.message}}
    except FileRejected as error:
        return {"error": {"code": error.code, "message": error.message}}
    except InvalidDecisions:
        message = "Les réponses ne correspondent plus aux corrections. Relancez l'analyse."
        return {"error": {"code": "answers_mismatch", "message": message}}
    return _facts(prepared) | {"quality_after": result["quality"]["after"].score}


def _prepare(folder: Path, task: dict[str, Any]) -> Prepared:
    source, sheet = folder / "source", task["sheet"]
    if task["types"] is None:
        if parts := _parts(folder, task):
            chosen = task["assembly"] and Choice(
                task["assembly"]["mode"], task["assembly"]["option"]
            )
            automatic = task["mode"] == "auto"
            return prepare(
                source, folder, parts=parts, assembly=chosen or None, automatic=automatic,
                progress=progress,
            )  # fmt: skip
        try:
            return prepare(source, folder, sheet, progress=progress)
        except SheetRequired as question:
            if task["mode"] == "review":
                raise
            return prepare(source, folder, question.sheets[0], progress=progress)
    # Les réponses citent des noms de colonnes, uniques dans un fichier importé.
    preview = json.loads((folder / "preview.json").read_text(encoding="utf-8"))
    places = {column["name"]: column["index"] for column in preview["columns"]}
    choices = {
        places[name]: TypeChoice(ColumnType(type_))
        for name, type_ in task["types"]["columns"].items()
    }
    marked = task["types"].get("sensitive")
    sensitive = None if marked is None else {places[name] for name in marked}
    return prepare(source, folder, sheet, choices, sensitive=sensitive, progress=progress)


def _parts(folder: Path, task: dict[str, Any]) -> list[Part]:
    """Plusieurs tableaux à réunir : des fichiers, ou les feuilles d'un classeur."""
    if task["names"]:
        paths = [folder / (f"source-{i}" if i else "source") for i in range(len(task["names"]))]
        return [Part(path, name) for path, name in zip(paths, task["names"], strict=True)]
    return [Part(folder / "source", sheet, sheet) for sheet in task["sheets"] or []]


def _explain(
    folder: Path,
    task: dict[str, Any],
    prepared: Prepared,
    analysis: Analysis,
    conclusion: Conclusion,
) -> Conclusion:
    """Fait expliquer les décisions. Au moindre problème, les textes standards restent."""
    if not task["ai"]:
        return conclusion
    try:
        columns = visible_columns(prepared.diagnosis.columns)
        explanation = Explanation(analysis, conclusion, task["objective"], columns)
        if not explanation.useful:
            return conclusion
        write_json(folder / "question.json", explanation.question())
        print("ask", flush=True)
        if sys.stdin.readline().strip() != "answered":
            return conclusion
        return explanation.apply(json.loads((folder / "answer.json").read_text(encoding="utf-8")))
    except Exception as error:
        log_failure(logging.getLogger("tamis"), error, job_id=folder.name, during="ia")
        return conclusion


def _facts(prepared: Prepared) -> dict[str, Any]:
    return {
        "rows": prepared.diagnosis.rows,
        "quality_before": prepared.diagnosis.quality.score,
        "engine_version": ENGINE_VERSION,
    }


def main() -> int:
    setup()
    # Mémoire du serveur épuisée : Linux arrête ce processus-ci, pas l'API.
    with suppress(OSError):
        Path("/proc/self/oom_score_adj").write_text("1000")
    folder = Path(sys.argv[1])
    try:
        outcome = run(folder)
    except Exception as error:
        log_failure(logging.getLogger("tamis"), error, job_id=folder.name)
        return 1
    write_json(folder / "outcome.json", outcome)
    return 0


if __name__ == "__main__":
    sys.exit(main())
