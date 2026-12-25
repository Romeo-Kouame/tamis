"""Dit en clair ce qui ne va pas : un ticket GitHub par vérification, envoyé par e-mail.

    python scripts/alerte.py surveillance --pannes pannes.txt
    python scripts/alerte.py surveillance --reussi

Chaque ligne de « pannes.txt » nomme un contrôle raté et ce qu'il a reçu : « api 503 ».
Une panne ouvre un ticket, la suivante s'y ajoute, le retour à la normale le ferme.
Le dépôt est public, ses tickets aussi : aucun texte reçu du serveur n'est recopié ici.
"""

import argparse
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

DEPOT = os.environ.get("GITHUB_REPOSITORY", "Romeo-Kouame/tamis")
SITE = "https://tamis-mocha.vercel.app"
RAILWAY = "[Railway](https://railway.com/dashboard), projet `tamis`"
MOIS = [
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
]
NOMS = {
    "surveillance": "contrôle du site",
    "sauvegarde": "sauvegarde de la base",
    "purge": "nettoyage quotidien",
}


@dataclass
class Panne:
    titre: str
    constat: str
    effet: str
    cause: str
    gestes: list[str]


def lire(code: str) -> str:
    """Le code reçu, en français."""
    if code == "000":
        return "aucune réponse, même après plusieurs essais"
    sens = {
        "401": "accès refusé",
        "403": "accès interdit",
        "404": "adresse introuvable",
        "429": "trop de demandes",
        "500": "erreur interne du serveur",
        "502": "le serveur ne démarre pas ou s'est arrêté",
        "503": "service indisponible",
        "504": "le serveur met trop de temps à répondre",
    }.get(code, "réponse inattendue")
    return f"{sens} (code {code})" if code.isdigit() else sens


def api_en_panne(code: str) -> Panne:
    introuvable = code == "404"
    return Panne(
        "le serveur d'analyse ne répond plus",
        f"Le serveur d'analyse (API) ne répond pas : {lire(code)}.",
        "Impossible de se connecter, de lancer une analyse ou d'utiliser l'API. "
        "L'accueil et la démo restent accessibles.",
        "Le service est arrêté ou supprimé chez Railway, souvent parce que le crédit est épuisé."
        if introuvable
        else "Le serveur s'est arrêté, ou le crédit Railway est épuisé.",
        [
            f"Ouvrez {RAILWAY}, service `tamis-api`. Regardez d'abord s'il reste du crédit.",
            "Si le service est arrêté, cliquez sur « Restart » dans le dernier déploiement.",
            "S'il refuse de démarrer, l'onglet « Logs » donne la raison.",
            "Vérifiez aussi que Railway lui-même n'est pas en panne : "
            "[état de Railway](https://status.railway.com).",
        ],
    )


def surveillance(controle: str, code: str) -> Panne:
    if controle == "site":
        return Panne(
            "le site ne s'affiche plus",
            f"La page d'accueil ne répond pas : {lire(code)}.",
            "Personne ne peut ouvrir Tamis. Les analyses et les données ne sont pas touchées.",
            "Une panne chez Vercel, une limite gratuite atteinte ou une mise en ligne ratée.",
            [
                f"Ouvrez {SITE} : le problème est peut-être déjà passé.",
                "Dans [Vercel](https://vercel.com), projet `tamis`, onglet « Deployments », "
                "regardez le dernier déploiement.",
                "S'il est en erreur, choisissez le précédent, puis « Instant Rollback ».",
                "Vérifiez aussi l'[état de Vercel](https://www.vercel-status.com).",
            ],
        )
    if controle == "api":
        return api_en_panne(code)
    return Panne(
        "la base de données ne répond plus",
        f"Le serveur d'analyse fonctionne, mais il ne peut pas lire la base : {lire(code)}.",
        "Impossible de se connecter ou d'ouvrir une analyse. Le site et la démo s'affichent.",
        "La base est arrêtée chez Neon, une limite gratuite du mois est atteinte, "
        "ou son mot de passe a changé.",
        [
            "Ouvrez [Neon](https://console.neon.tech) et regardez si un message signale "
            "une limite atteinte.",
            "Si vous avez changé un mot de passe de la base, mettez-le aussi à jour sur Railway.",
            "Vérifiez l'[état de Neon](https://neonstatus.com).",
            "Si la base est perdue, suivez "
            f"[le guide de restauration](https://github.com/{DEPOT}/blob/main/docs/SAUVEGARDE.md).",
        ],
    )


def entretien(quoi: str, code: str) -> Panne:
    """Sauvegarde et purge : deux appels protégés à l'API."""
    sauvegarde = quoi == "sauvegarde"
    titre = (
        "la sauvegarde de la nuit n'a pas été faite"
        if sauvegarde
        else "les fichiers expirés n'ont pas été effacés"
    )
    effet = (
        "Tamis fonctionne. Les copies des nuits précédentes restent disponibles 14 jours ; "
        "seule celle de cette nuit manque."
        if sauvegarde
        else "Tamis fonctionne. Des fichiers de plus de 7 jours restent stockés plus longtemps "
        "que promis."
    )
    relancer = (
        f"Relancez-la : [{quoi}](https://github.com/{DEPOT}/actions/workflows/{quoi}.yml), "
        "bouton « Run workflow »."
    )
    if code == "401":
        return Panne(
            titre,
            "Le serveur a refusé la demande : le jeton d'entretien n'est plus le bon.",
            effet,
            "`MAINTENANCE_TOKEN` a changé sur Railway ou sur GitHub, mais pas aux deux endroits.",
            [
                "Remettez la même valeur dans les variables de Railway et dans les secrets "
                f"[GitHub Actions](https://github.com/{DEPOT}/settings/secrets/actions).",
                relancer,
            ],
        )
    if code == "no_backup_key":
        return Panne(
            titre,
            "Le serveur n'a pas la clé publique qui ferme les sauvegardes.",
            effet,
            "La variable `BACKUP_PUBLIC_KEY` a disparu de Railway.",
            [f"Remettez `BACKUP_PUBLIC_KEY` dans {RAILWAY}, onglet « Variables ».", relancer],
        )
    if code == "empty_database":
        return Panne(
            "la base de données est vide",
            "La base ne contient plus aucun compte. Rien n'a été copié, et les anciennes "
            "sauvegardes sont intactes.",
            "Plus personne ne peut se connecter.",
            "La base a été effacée ou remplacée, ou le serveur est relié à la mauvaise base.",
            [
                "Ne relancez rien avant d'avoir compris : les sauvegardes sont gardées 14 jours.",
                "Vérifiez dans [Neon](https://console.neon.tech) que la base existe toujours.",
                "Si elle est perdue, suivez "
                f"[le guide de restauration](https://github.com/{DEPOT}/blob/main/docs/SAUVEGARDE.md).",
            ],
        )
    if code.startswith("echecs-"):
        nombre = int(code.removeprefix("echecs-"))
        dossiers = f"{nombre} dossiers" if nombre > 1 else "un dossier"
        return Panne(
            titre,
            f"Le nettoyage a tourné, mais n'a pas pu effacer {dossiers}.",
            effet,
            "L'espace de fichiers de Railway a refusé l'effacement, souvent pour un court moment.",
            [
                "Rien d'urgent : un nouvel essai a lieu la nuit prochaine.",
                f"Si ce message revient demain, ouvrez {RAILWAY}, service `tamis-api`, onglet "
                "« Logs », et cherchez « purge ».",
            ],
        )
    panne = api_en_panne(code)
    return Panne(
        titre,
        f"Le serveur d'analyse n'a pas pu la faire : {lire(code)}."
        if sauvegarde
        else f"Le serveur d'analyse n'a pas pu les effacer : {lire(code)}.",
        effet if code not in ("000", "404", "502") else f"{effet} {panne.effet}",
        "Le serveur, la base de données ou l'espace de fichiers n'a pas répondu.",
        [relancer, *panne.gestes],
    )


def inconnue(verification: str) -> Panne:
    return Panne(
        f"la vérification « {NOMS[verification]} » s'est arrêtée",
        "Elle ne s'est pas terminée, et n'a donc rien pu conclure.",
        "Tamis fonctionne peut-être très bien : on ne le sait pas.",
        "Une panne de GitHub Actions, ou une attente trop longue.",
        [
            f"Ouvrez {SITE} pour voir si tout va bien.",
            "Relancez la vérification depuis le journal ci-dessous.",
            "Vérifiez l'[état de GitHub](https://www.githubstatus.com).",
        ],
    )


def expliquer(verification: str, lignes: list[str]) -> list[Panne]:
    ratees = dict(ligne.split(maxsplit=1) for ligne in lignes if len(ligne.split()) == 2)
    if not ratees:
        return [inconnue(verification)]
    if verification != "surveillance":
        return [entretien(verification, code.strip()) for code in ratees.values()]
    # Sans serveur, la base ne peut pas être contrôlée : une seule cause, un seul message.
    if "api" in ratees:
        ratees.pop("base", None)
    return [surveillance(controle, code.strip()) for controle, code in ratees.items()]


def ecrire(pannes: list[Panne], quand: datetime, journal: str, essai: bool) -> tuple[str, str]:
    """Le titre, qui devient l'objet de l'e-mail, et le texte."""
    titre = " et ".join(panne.titre for panne in pannes)
    titre = f"{'Essai' if essai else 'Panne'} : {titre}"
    moment = f"{quand.day} {MOIS[quand.month - 1]} {quand.year} à {quand.hour} h {quand.minute:02d}"
    texte = [f"@{DEPOT.split('/')[0]}, constaté le {moment}, heure d'Abidjan."]
    if essai:
        texte.insert(0, "**Ceci est un essai. Tamis fonctionne, vous n'avez rien à faire.**")
    for panne in pannes:
        if len(pannes) > 1:
            texte.append(f"## {panne.titre[0].upper()}{panne.titre[1:]}")
        texte += [
            f"**Ce qui ne va pas** : {panne.constat}",
            f"**Conséquence** : {panne.effet}",
            f"**Cause probable** : {panne.cause}",
            "**Que faire** :\n\n" + "\n".join(f"{i}. {g}" for i, g in enumerate(panne.gestes, 1)),
        ]
    texte.append(f"[Journal de la vérification]({journal})")
    return titre, "\n\n".join(texte)


def gh(*arguments: str, entree: str | None = None) -> str:
    return subprocess.run(  # noqa: S603
        ["gh", *arguments, "--repo", DEPOT],  # noqa: S607
        input=entree,
        check=True,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    ).stdout.strip()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    lecteur = argparse.ArgumentParser(description=__doc__)
    lecteur.add_argument("verification", choices=NOMS)
    lecteur.add_argument("--pannes", type=Path)
    lecteur.add_argument("--reussi", action="store_true")
    lecteur.add_argument("--essai", action="store_true", help="annonce une panne simulée")
    lecteur.add_argument("--montrer", action="store_true", help="affiche le message sans l'envoyer")
    choix = lecteur.parse_args()

    # Seul le dépôt peut poser une étiquette : un inconnu ne détourne pas le suivi.
    etiquette = f"panne-{choix.verification}"
    recherche = ("issue", "list", "--label", etiquette, "--state", "open", "--limit", "1")
    if choix.reussi:
        if ouvert := gh(*recherche, "--json", "number", "--jq", ".[].number"):
            nom = NOMS[choix.verification]
            retour = f"Tout est rétabli : la vérification « {nom} » vient de réussir."
            gh("issue", "close", ouvert, "--comment", retour)
            print(f"Ticket {ouvert} fermé.")
        return

    lignes = choix.pannes.read_text("utf-8").splitlines() if choix.pannes.exists() else []
    journal = (
        f"https://github.com/{DEPOT}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
        if "GITHUB_RUN_ID" in os.environ
        else f"https://github.com/{DEPOT}/actions"
    )
    pannes = expliquer(choix.verification, lignes)
    titre, texte = ecrire(pannes, datetime.now(UTC), journal, choix.essai)
    if choix.montrer:
        print(titre, texte, sep="\n\n")
        return
    if ouvert := gh(*recherche, "--json", "number", "--jq", ".[].number"):
        # Même panne, ou une autre : le titre suit, et le commentaire repart par e-mail.
        gh("issue", "edit", ouvert, "--title", titre)
        gh("issue", "comment", ouvert, "--body-file", "-", entree=texte)
        print(f"Ticket {ouvert} complété.")
        return
    couleur = ("--color", "B3202C", "--description", "Ouvert par une vérification automatique")
    gh("label", "create", etiquette, *couleur, "--force")
    proprietaire = DEPOT.split("/")[0]
    options = ("--title", titre, "--label", etiquette, "--assignee", proprietaire)
    print(gh("issue", "create", *options, "--body-file", "-", entree=texte))


if __name__ == "__main__":
    main()
