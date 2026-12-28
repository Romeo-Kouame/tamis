"""Dit ce qui ne va pas et comment le régler : un ticket GitHub, envoyé par e-mail.

    python scripts/alerte.py surveillance --pannes pannes.txt
    python scripts/alerte.py surveillance --reussi
    python scripts/alerte.py demandes --attente 2 --nouvelles 1
    python scripts/alerte.py messages --attente 1 --nouvelles 1
    python scripts/alerte.py erreurs --attente 1 --nouvelles 1

Chaque ligne de « pannes.txt » nomme un contrôle raté et ce qu'il a reçu : « api 503 ».
Une panne ouvre un ticket, la suivante s'y ajoute, le retour à la normale le ferme.
Le dépôt est public, ses tickets aussi : aucun texte reçu du serveur n'est recopié ici.
"""

import argparse
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

DEPOT = os.environ.get("GITHUB_REPOSITORY", "Romeo-Kouame/tamis")
RAILWAY = "[Railway](https://railway.com/dashboard), projet `tamis`"
NOMS = {
    "surveillance": "contrôle du site",
    "sauvegarde": "sauvegarde de la base",
    "purge": "nettoyage quotidien",
}


@dataclass
class Panne:
    """Le problème en une phrase, puis les gestes qui le règlent, dans l'ordre."""

    titre: str
    constat: str
    gestes: list[str]


def workflow(verification: str) -> str:
    return f"https://github.com/{DEPOT}/actions/workflows/{verification}.yml"


def relancer(verification: str, nom: str) -> str:
    return (
        f"Ouvrez [cette page]({workflow(verification)}), cliquez sur « Run workflow », puis sur le "
        f"bouton vert, pour relancer {nom}."
    )


REDEMARRER = [
    f"Ouvrez {RAILWAY}, puis le service `tamis-api`.",
    "Dans « Deployments », ouvrez le menu ⋮ du premier déploiement et cliquez sur « Restart ».",
    "Si Railway annonce un crédit épuisé, choisissez d'abord une offre dans « Settings » "
    "du compte, puis recommencez.",
]
RESTAURER = (
    f"[Suivez ce guide](https://github.com/{DEPOT}/blob/main/docs/SAUVEGARDE.md), "
    "partie « Restaurer pour de vrai »."
)


def lire(code: str) -> str:
    """Le code reçu, en français."""
    if code == "000":
        return "aucune réponse"
    sens = {
        "401": "accès refusé",
        "403": "accès interdit",
        "404": "adresse introuvable",
        "429": "trop de demandes",
        "500": "erreur interne",
        "502": "serveur arrêté",
        "503": "service indisponible",
        "504": "réponse trop lente",
    }.get(code, "réponse inattendue")
    return f"{sens}, code {code}"


def surveillance(controle: str, code: str) -> Panne:
    if controle == "site":
        return Panne(
            "le site ne s'affiche plus",
            f"La page d'accueil de Tamis ne s'ouvre plus ({lire(code)}).",
            [
                "Ouvrez [Vercel](https://vercel.com), projet `tamis`, onglet « Deployments ».",
                "Sur l'avant-dernier déploiement réussi, ouvrez le menu ⋯ et cliquez sur "
                "« Instant Rollback ».",
            ],
        )
    if controle == "api":
        return Panne(
            "le serveur d'analyse ne répond plus",
            f"Personne ne peut se connecter ni lancer une analyse ({lire(code)}).",
            REDEMARRER,
        )
    return Panne(
        "la base de données ne répond plus",
        f"Personne ne peut se connecter ni ouvrir une analyse ({lire(code)}).",
        [
            "Ouvrez [Neon](https://console.neon.tech), projet de Tamis.",
            "S'il annonce une limite atteinte, attendez le 1er du mois : la base repart seule. "
            "Pour aller plus vite, choisissez une offre payante.",
            f"Sinon, ouvrez {RAILWAY}, service `tamis-api`, « Deployments », menu ⋮, « Restart ».",
        ],
    )


def entretien(quoi: str, code: str) -> Panne:
    """Sauvegarde et purge : deux appels protégés à l'API."""
    if quoi == "sauvegarde":
        titre, nom = "la sauvegarde de la nuit n'a pas été faite", "la sauvegarde"
        effet = "Tamis fonctionne, mais la copie de cette nuit manque"
    else:
        titre, nom = "les fichiers expirés n'ont pas été effacés", "le nettoyage"
        effet = "Tamis fonctionne, mais des fichiers de plus de 7 jours sont encore là"
    encore = relancer(quoi, nom)
    if code == "401":
        return Panne(
            titre,
            f"{effet} : le serveur refuse le jeton `MAINTENANCE_TOKEN`.",
            [
                "Dans `.env.production`, sur votre PC, copiez la valeur de `MAINTENANCE_TOKEN`.",
                f"Collez-la dans [les secrets de GitHub](https://github.com/{DEPOT}/settings/secrets/actions).",
                f"Collez-la aussi dans {RAILWAY}, service `tamis-api`, onglet « Variables ».",
                encore,
            ],
        )
    if code == "no_backup_key":
        return Panne(
            titre,
            f"{effet} : la variable `BACKUP_PUBLIC_KEY` a disparu du serveur.",
            [
                "Dans `.env.production`, sur votre PC, copiez la valeur de `BACKUP_PUBLIC_KEY`.",
                f"Collez-la dans {RAILWAY}, service `tamis-api`, onglet « Variables », sous le nom "
                "`BACKUP_PUBLIC_KEY`.",
                encore,
            ],
        )
    if code == "empty_database":
        return Panne(
            "la base de données est vide",
            "Elle ne contient plus aucun compte. Les anciennes sauvegardes sont intactes.",
            [RESTAURER],
        )
    if code.startswith("planifications-"):
        return Panne(
            "les analyses planifiées ne sont pas parties",
            f"Tamis fonctionne, mais les feuilles prévues cette nuit n'ont pas été relues "
            f"({lire(code.removeprefix('planifications-'))}). Elles le seront la nuit prochaine.",
            [f"Pour ne pas attendre : {encore[0].lower()}{encore[1:]}"],
        )
    if code.startswith("echecs-"):
        nombre = int(code.removeprefix("echecs-"))
        reste = f"{nombre} dossiers n'ont" if nombre > 1 else "Un dossier n'a"
        return Panne(titre, f"{reste} pas pu être effacé{'s' if nombre > 1 else ''}.", [encore])
    return Panne(titre, f"{effet} ({lire(code)}).", [*REDEMARRER, encore])


def inconnue(verification: str) -> Panne:
    return Panne(
        f"la vérification « {NOMS[verification]} » s'est arrêtée",
        "Elle n'a rien pu conclure : Tamis fonctionne peut-être très bien.",
        [relancer(verification, "la vérification")],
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


def ecrire(pannes: list[Panne], verification: str, essai: bool) -> tuple[str, str]:
    """Le titre, qui devient l'objet de l'e-mail, et le texte."""
    titre = " et ".join(panne.titre for panne in pannes)
    texte = ["**Ceci est un essai : ne faites rien.** Une vraie panne donnerait :"] if essai else []
    for panne in pannes:
        gestes = "\n".join(f"{i}. {geste}" for i, geste in enumerate(panne.gestes, 1))
        texte += [panne.constat, f"**Pour lever la panne :**\n\n{gestes}"]
    if verification == "surveillance":
        texte.append(
            "Un e-mail vous dira que tout est rétabli au prochain contrôle, vers 6 h 43 ou 18 h 43."
            f" Pour le savoir tout de suite, [relancez le contrôle]({workflow(verification)})."
        )
    return f"{'Essai' if essai else 'Panne'} : {titre}", "\n\n".join(texte)


def demandes(attente: int) -> tuple[str, str]:
    """Des visiteurs demandent une clé. Ni nom ni adresse : ce ticket est public."""
    titre = f"{attente} demandes de clé à lire" if attente > 1 else "Une demande de clé à lire"
    gestes = [
        "Connectez-vous à Tamis, puis ouvrez [Clés API](https://tamis-mocha.vercel.app/cles).",
        "Pour accepter : « Créer sa clé », copiez la clé, puis « Écrire l'e-mail ».",
        "Effacez ensuite la demande. Pour refuser, effacez-la simplement.",
    ]
    liste = "\n".join(f"{i}. {geste}" for i, geste in enumerate(gestes, 1))
    return titre, f"Quelqu'un aimerait utiliser Tamis avec ses propres fichiers.\n\n{liste}"


def messages(attente: int) -> tuple[str, str]:
    """La page Contact a reçu des messages. Leur texte reste sur le site : ce ticket est public."""
    titre = f"{attente} messages à lire" if attente > 1 else "Un message à lire"
    gestes = [
        "Connectez-vous à Tamis, puis ouvrez [Messages](https://tamis-mocha.vercel.app/messages).",
        "Cliquez sur « Répondre » : votre messagerie s'ouvre avec la bonne adresse.",
        "Effacez ensuite le message.",
    ]
    liste = "\n".join(f"{i}. {geste}" for i, geste in enumerate(gestes, 1))
    return titre, f"Quelqu'un vous a écrit par la page Contact de Tamis.\n\n{liste}"


def erreurs(attente: int) -> tuple[str, str]:
    """Le navigateur d'un visiteur a buté. Le détail reste sur le site : ce ticket est public."""
    titre = f"{attente} erreurs sur le site" if attente > 1 else "Une erreur sur le site"
    gestes = [
        "Connectez-vous à Tamis, puis ouvrez [Messages](https://tamis-mocha.vercel.app/messages).",
        "Dans « Erreurs du site », cliquez sur « Copier le détail ».",
        "Collez-le à Claude, en lui demandant de corriger.",
        "Une fois la correction en ligne, effacez l'erreur. Si elle revient, vous le saurez.",
    ]
    liste = "\n".join(f"{i}. {geste}" for i, geste in enumerate(gestes, 1))
    return titre, f"Un visiteur a rencontré un problème. Tamis fonctionne toujours.\n\n{liste}"


COURRIER = {
    "demandes": (demandes, "demande-cle", "Un visiteur demande une clé"),
    "messages": (messages, "message", "Un visiteur a écrit par la page Contact"),
    "erreurs": (erreurs, "erreur-site", "Le navigateur d'un visiteur a buté"),
}


def signaler(quoi: str, attente: int, nouvelles: int) -> None:
    """Un e-mail par arrivée, pas un par nuit. Le ticket se ferme quand tout est traité."""
    rediger, etiquette, sens = COURRIER[quoi]
    recherche = ("issue", "list", "--label", etiquette, "--state", "open", "--limit", "1")
    ouvert = gh(*recherche, "--json", "number", "--jq", ".[].number")
    if not attente:
        if ouvert:
            gh("issue", "close", ouvert, "--comment", "Tout est traité.")
        return
    titre, texte = rediger(attente)
    if not ouvert:
        couleur = ("--color", "2B339E", "--description", sens)
        gh("label", "create", etiquette, *couleur, "--force")
        options = ("--title", titre, "--label", etiquette, "--assignee", DEPOT.split("/")[0])
        gh("issue", "create", *options, "--body-file", "-", entree=texte)
    elif nouvelles:
        gh("issue", "edit", ouvert, "--title", titre)
        gh("issue", "comment", ouvert, "--body-file", "-", entree=f"{titre}.\n\n{texte}")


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
    lecteur.add_argument("verification", choices=[*NOMS, *COURRIER])
    lecteur.add_argument("--pannes", type=Path)
    lecteur.add_argument("--reussi", action="store_true")
    lecteur.add_argument("--essai", action="store_true", help="annonce une panne simulée")
    lecteur.add_argument("--montrer", action="store_true", help="affiche le message sans l'envoyer")
    lecteur.add_argument(
        "--attente", type=int, default=0, help="demandes, messages ou erreurs à lire"
    )
    lecteur.add_argument("--nouvelles", type=int, default=0, help="dont celles de la veille")
    choix = lecteur.parse_args()
    if choix.verification in COURRIER:
        if choix.montrer:
            print(*COURRIER[choix.verification][0](choix.attente), sep="\n\n")
        else:
            signaler(choix.verification, choix.attente, choix.nouvelles)
        return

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
    pannes = expliquer(choix.verification, lignes)
    titre, texte = ecrire(pannes, choix.verification, choix.essai)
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
