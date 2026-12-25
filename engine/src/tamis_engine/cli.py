"""Commande locale : tamis analyser ventes.csv --objectif "Augmenter la marge"."""

import argparse
import io
import shutil
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO
from unicodedata import category

from tamis_engine.cleaning import Correction, Decision
from tamis_engine.decisions import CONFIDENCE_NAMES
from tamis_engine.errors import FileRejected, SheetRequired
from tamis_engine.export_names import EXPORTS
from tamis_engine.pipeline import complete, prepare


def main(arguments: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="tamis", description="Du fichier brut aux décisions.")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("analyser", help="nettoyer et analyser un fichier CSV ou Excel")
    run.add_argument("fichier", type=Path)
    run.add_argument("--objectif", default="", help="ce que vous cherchez à savoir")
    run.add_argument("--feuille", help="feuille Excel à lire")
    run.add_argument("--sortie", type=Path, help="dossier des résultats, à créer")
    run.add_argument(
        "--valider", action="store_true", help="demander votre accord pour chaque correction"
    )
    options = parser.parse_args(arguments)

    source: Path = options.fichier
    if not source.is_file():
        return _fail(f"Fichier introuvable : {source}")
    target = options.sortie or _free_folder(source)
    if target.exists():
        return _fail(f"Le dossier {target} existe déjà. Choisissez-en un autre.")

    with tempfile.TemporaryDirectory(prefix="tamis-") as name:
        folder = Path(name)
        try:
            _say("Lecture et diagnostic…")
            prepared = prepare(source, folder, options.feuille)
            answers = _ask(prepared.corrections) if options.valider else None
            _say("Nettoyage et analyse…")
            result = complete(
                folder, prepared, answers, name=source.name, objective=options.objectif
            )
        except SheetRequired as error:
            sheets = ", ".join(f"« {sheet} »" for sheet in error.sheets)
            return _fail(f"Plusieurs feuilles : {sheets}. Choisissez avec --feuille.")
        except FileRejected as error:
            return _fail(str(error))
        except EOFError, KeyboardInterrupt:
            return _fail("Analyse interrompue. Rien n'a été écrit.")
        target.mkdir(parents=True)
        for internal, public in EXPORTS.items():
            shutil.copyfile(folder / internal, target / public)

    quality = result["quality"]
    _say(f"\nQualité : {quality['before'].score} → {quality['after'].score} sur 100")
    if pending := result["corrections"]["pending"]:
        _say(f"Corrections à risque non appliquées : {pending}. Ajoutez --valider pour choisir.")
    if result["message"]:
        _say(f"\n{result['message']}")
    for decision in result["decisions"]:
        _say(f"\n[Confiance {CONFIDENCE_NAMES[decision.confidence]}] {decision.title}")
        _say(f"  {decision.evidence}\n  → {decision.action}")
    _say(f"\nRésultats dans {target}")
    return 0


def _say(text: str, file: TextIO | None = None) -> None:
    """Un fichier piégé peut contenir des caractères qui commandent le terminal : on les retire."""
    print("".join(c for c in text if c == "\n" or category(c)[0] != "C"), file=file)


def _fail(message: str) -> int:
    _say(message, file=sys.stderr)
    return 1


def _free_folder(source: Path) -> Path:
    base = Path(f"tamis-{source.stem}")
    return next(
        path
        for i in range(1, 10_000)
        if not (path := base if i == 1 else Path(f"{base}-{i}")).exists()
    )


def _ask(corrections: list[Correction]) -> dict[str, Decision]:
    questions = [c for c in corrections if not c.safe]
    answers = {}
    for place, c in enumerate(questions, 1):
        _say(f"\n({place}/{len(questions)}) {c.title}\n  {c.reason}")
        for e in c.examples[:3]:
            after = "vide" if e.suggestion is None else e.suggestion
            _say(f"  ligne {e.row} : {'vide' if e.value is None else e.value} → {after}")
        if len(c.options) < 2:
            answers[c.id] = Decision(_choice("Accepter ? (o/n) ", ["o", "n"]) == "o")
            continue
        for i, option in enumerate(c.options, 1):
            _say(f"  {i}. {option.label}")
        reply = _choice(
            "Numéro, ou n pour refuser : ", [*map(str, range(1, len(c.options) + 1)), "n"]
        )
        answers[c.id] = (
            Decision(False) if reply == "n" else Decision(True, c.options[int(reply) - 1].method)
        )
    return answers


def _choice(prompt: str, allowed: list[str]) -> str:
    while (reply := input(f"  {prompt}").strip().lower()) not in allowed:
        _say(f"  Répondez par {', '.join(allowed)}.")
    return reply


if __name__ == "__main__":
    sys.exit(main())
