"""Le texte des alertes : ce que reçoit le propriétaire quand une vérification échoue."""

import importlib.util
import sys
from pathlib import Path

import pytest

CHEMIN = Path(__file__).parents[2] / "scripts/alerte.py"
description = importlib.util.spec_from_file_location("alerte", CHEMIN)
assert description and description.loader
alerte = importlib.util.module_from_spec(description)
sys.modules["alerte"] = alerte
description.loader.exec_module(alerte)


def message(verification: str, *lignes: str, essai: bool = False) -> tuple[str, str]:
    pannes = alerte.expliquer(verification, list(lignes))
    titre, texte = alerte.ecrire(pannes, verification, essai)
    return titre, texte


@pytest.mark.parametrize(
    ("verification", "ligne", "titre", "constat"),
    [
        ("surveillance", "site 500", "le site ne s'affiche plus", "erreur interne"),
        ("surveillance", "api 000", "le serveur d'analyse ne répond plus", "aucune réponse"),
        ("surveillance", "base 503", "la base de données ne répond plus", "service indisponible"),
        ("sauvegarde", "sauvegarde 502", "la sauvegarde de la nuit", "serveur arrêté"),
        ("sauvegarde", "sauvegarde 401", "la sauvegarde de la nuit", "MAINTENANCE_TOKEN"),
        ("sauvegarde", "sauvegarde no_backup_key", "la sauvegarde", "BACKUP_PUBLIC_KEY"),
        ("sauvegarde", "sauvegarde empty_database", "la base de données est vide", "aucun compte"),
        ("purge", "purge echecs-3", "les fichiers expirés", "3 dossiers"),
        ("purge", "purge planifications-504", "les analyses planifiées", "trop lente"),
        ("purge", "purge 504", "les fichiers expirés", "trop lente"),
        ("purge", "purge 418", "les fichiers expirés", "réponse inattendue, code 418"),
    ],
)
def test_chaque_panne_dit_quoi_et_que_faire(
    verification: str, ligne: str, titre: str, constat: str
) -> None:
    objet, texte = message(verification, ligne)
    assert objet.startswith(f"Panne : {titre}")
    assert constat in texte
    # Court : une phrase, puis des gestes numérotés.
    assert texte.count("**") == 2
    assert "**Pour lever la panne :**\n\n1. " in texte
    assert len(texte) < 1100


def test_sans_serveur_la_base_n_est_pas_accusee() -> None:
    objet, texte = message("surveillance", "api 502", "base 502")
    assert objet == "Panne : le serveur d'analyse ne répond plus"
    assert "Neon" not in texte


def test_deux_pannes_ont_chacune_leur_partie() -> None:
    objet, texte = message("surveillance", "site 500", "api 502")
    assert objet == "Panne : le site ne s'affiche plus et le serveur d'analyse ne répond plus"
    assert texte.count("Pour lever la panne") == 2


def test_un_arret_sans_explication_le_dit() -> None:
    objet, texte = message("purge")
    assert objet == "Panne : la vérification « nettoyage quotidien » s'est arrêtée"
    assert "relancer la vérification" in texte


def test_un_essai_ne_fait_pas_peur() -> None:
    objet, texte = message("surveillance", "api 503", essai=True)
    assert objet.startswith("Essai :")
    assert texte.startswith("**Ceci est un essai : ne faites rien.**")


@pytest.mark.parametrize(
    ("attente", "nouvelles", "ouvert", "gestes"),
    [
        (0, 0, "", []),
        (0, 0, "7", ["close"]),
        (1, 1, "", ["create"]),
        (2, 0, "7", []),  # déjà annoncées : pas d'e-mail chaque nuit
        (2, 1, "7", ["edit", "comment"]),
    ],
)
def test_une_demande_de_cle_est_annoncee_une_fois(
    monkeypatch: pytest.MonkeyPatch, attente: int, nouvelles: int, ouvert: str, gestes: list[str]
) -> None:
    faits: list[tuple[str, ...]] = []

    def gh(*arguments: str, entree: str | None = None) -> str:
        faits.append(arguments)
        return ouvert if arguments[1] == "list" else ""

    monkeypatch.setattr(alerte, "gh", gh)
    alerte.signaler("demandes", attente, nouvelles)
    assert [f[1] for f in faits if f[0] == "issue" and f[1] != "list"] == gestes


def test_un_message_recu_est_annonce_sans_son_texte() -> None:
    titre, texte = alerte.messages(1)
    assert titre == "Un message à lire"
    assert "/messages" in texte
    assert alerte.messages(3)[0] == "3 messages à lire"


def test_une_erreur_du_site_dit_que_faire() -> None:
    titre, texte = alerte.erreurs(1)
    assert titre == "Une erreur sur le site"
    assert "Tamis fonctionne toujours" in texte and "/messages" in texte
    assert alerte.erreurs(4)[0] == "4 erreurs sur le site"
