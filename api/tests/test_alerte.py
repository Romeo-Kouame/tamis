"""Le texte des alertes : ce que reçoit le propriétaire quand une vérification échoue."""

import importlib.util
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

CHEMIN = Path(__file__).parents[2] / "scripts/alerte.py"
description = importlib.util.spec_from_file_location("alerte", CHEMIN)
assert description and description.loader
alerte = importlib.util.module_from_spec(description)
sys.modules["alerte"] = alerte
description.loader.exec_module(alerte)
QUAND = datetime(2026, 12, 25, 6, 5, tzinfo=UTC)


def message(verification: str, *lignes: str, essai: bool = False) -> tuple[str, str]:
    pannes = alerte.expliquer(verification, list(lignes))
    titre, texte = alerte.ecrire(pannes, QUAND, "https://exemple.test/journal", essai)
    return titre, texte


@pytest.mark.parametrize(
    ("verification", "ligne", "titre", "constat"),
    [
        ("surveillance", "site 500", "le site ne s'affiche plus", "erreur interne"),
        ("surveillance", "api 000", "le serveur d'analyse ne répond plus", "aucune réponse"),
        ("surveillance", "base 503", "la base de données ne répond plus", "service indisponible"),
        ("sauvegarde", "sauvegarde 502", "la sauvegarde de la nuit", "ne démarre pas"),
        ("sauvegarde", "sauvegarde 401", "la sauvegarde de la nuit", "jeton d'entretien"),
        ("sauvegarde", "sauvegarde no_backup_key", "la sauvegarde", "clé publique"),
        ("sauvegarde", "sauvegarde empty_database", "la base de données est vide", "aucun compte"),
        ("purge", "purge echecs-3", "les fichiers expirés", "3 dossiers"),
        ("purge", "purge 504", "les fichiers expirés", "trop de temps"),
        ("purge", "purge 418", "les fichiers expirés", "réponse inattendue (code 418)"),
    ],
)
def test_chaque_panne_dit_quoi_et_que_faire(
    verification: str, ligne: str, titre: str, constat: str
) -> None:
    objet, texte = message(verification, ligne)
    assert objet.startswith(f"Panne : {titre}")
    assert constat in texte
    for partie in ("Ce qui ne va pas", "Conséquence", "Cause probable", "Que faire"):
        assert f"**{partie}** :" in texte
    assert "25 décembre 2026 à 6 h 05" in texte
    assert re.search(r"^1\. .", texte, re.MULTILINE)


def test_sans_serveur_la_base_n_est_pas_accusee() -> None:
    objet, texte = message("surveillance", "api 502", "base 502")
    assert objet == "Panne : le serveur d'analyse ne répond plus"
    assert "Neon" not in texte


def test_deux_pannes_ont_chacune_leur_partie() -> None:
    objet, texte = message("surveillance", "site 500", "api 502")
    assert objet == "Panne : le site ne s'affiche plus et le serveur d'analyse ne répond plus"
    assert texte.count("## ") == 2


def test_un_arret_sans_explication_le_dit() -> None:
    objet, texte = message("purge")
    assert objet == "Panne : la vérification « nettoyage quotidien » s'est arrêtée"
    assert "on ne le sait pas" in texte


def test_un_essai_ne_fait_pas_peur() -> None:
    objet, texte = message("surveillance", "api 503", essai=True)
    assert objet.startswith("Essai :")
    assert texte.startswith("**Ceci est un essai.")
