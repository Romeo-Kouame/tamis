# Sauvegarde et restauration

Chaque nuit à 2 h 47 (UTC), GitHub Actions demande à l'API de copier la base. L'API chiffre la copie, puis la range dans l'espace de fichiers privé de Railway, dossier `sauvegardes/`. Les copies sont gardées 14 jours. Si l'opération échoue, un e-mail dit pourquoi et quoi faire.

## Ce qui est sauvegardé

| Gardé | Pas gardé |
|---|---|
| Compte du propriétaire, comptes ouverts par e-mail, clés API (empreintes seulement), analyses, réponses aux validations, choix de nettoyage retenus, planifications (lien chiffré), objectifs, compteurs | Fichiers envoyés et résultats (effacés au bout de 7 jours), sessions, jetons, clés d'accès, codes et échecs de connexion, erreurs du site, annonces, commentaires, e-mails à envoyer, double vérification, décisions suivies |

La structure des tables n'est pas dans la copie : elle est dans les migrations du dépôt.

## La clé

Le serveur n'a que la clé publique, `BACKUP_PUBLIC_KEY`. Elle ferme les sauvegardes et ne peut pas les ouvrir. La clé privée est un petit fichier texte sur le PC du propriétaire : `Documents\Tamis\cle-sauvegarde.txt`.

- **Sans ce fichier, toutes les sauvegardes sont perdues.** Gardez-en une copie hors du PC : clé USB ou gestionnaire de mots de passe.
- Ne l'envoyez à personne et ne la mettez jamais dans le dépôt.
- Pour la créer : `uv run tamis-admin cle-sauvegarde`. La commande refuse de remplacer une clé existante.

## Essai de restauration, chaque trimestre

```bash
docker compose up -d --wait
uv run --env-file .env.production scripts/essai_restauration.py
```

La dernière sauvegarde est téléchargée, ouverte et restaurée dans une base jetable sur ce PC. La commande doit finir par « ESSAI RÉUSSI ».

## Restaurer pour de vrai

1. Créez une base vide chez Neon.
2. Dans `.env.production`, remplacez l'adresse de `DATABASE_URL_MIGRATION` par celle de la nouvelle base.
3. Créez les tables : `uv run --env-file .env.production alembic -c api/alembic.ini upgrade head`
4. Remplissez-les : `uv run --env-file .env.production tamis-admin restaurer`. La commande refuse d'écrire dans une base qui contient déjà des lignes.
5. Donnez un mot de passe aux rôles `tamis_api` et `tamis_system`, puis mettez les adresses `DATABASE_URL_API` et `DATABASE_URL_SYSTEM` à jour dans `.env.production` et sur Railway.
6. **Révoquez à nouveau les clés révoquées depuis la sauvegarde** : elles sont redevenues actives. Si vous avez changé votre mot de passe entre-temps, changez-le encore.
7. **Supprimez à nouveau les comptes supprimés depuis la sauvegarde** : ils sont revenus, eux aussi. Leurs propriétaires avaient demandé leur effacement.

8. **Réactivez la double vérification** dans « Mon compte » : elle n'est pas dans la copie. D'ici là, le mot de passe suffit pour entrer. Si `IP_HASH_SECRET` a changé, les liens planifiés ne se lisent plus : recréez les planifications.

Si l'API ne répond plus, téléchargez le fichier depuis Railway, puis ajoutez `--fichier CHEMIN` à la commande de l'étape 4.

Le format est ouvert : sans Tamis, l'outil [age](https://age-encryption.org) ouvre le fichier, qui contient une archive zip avec un CSV par table.

## Les alertes par e-mail

La surveillance, la sauvegarde et la purge préviennent de la même façon. Un échec ouvre un ticket dans l'onglet « Issues » du dépôt, et GitHub en envoie le texte par e-mail : ce qui ne va pas en une phrase, puis les gestes à faire pour lever la panne. Si la panne dure, chaque contrôle complète le même ticket. Dès que tout remarche, le ticket se ferme et un dernier e-mail le dit.

- **Les tickets sont publics**, comme le dépôt. Les textes sont écrits d'avance dans `scripts/alerte.py` : rien de ce que répond le serveur n'y est recopié.
- **Pour recevoir ces e-mails** : [réglages de GitHub](https://github.com/settings/notifications), « Participating, @mentions and custom » avec « Email ». Gardez aussi « Actions » avec « Email » : c'est le secours. Si le ticket ne peut pas être créé, GitHub envoie son message standard, en anglais. Sinon la tâche apparaît en vert dans « Actions », et le ticket fait foi.
- **Pour essayer** : `gh workflow run surveillance.yml -f panne=api` (ou `site`, `base`), puis `gh workflow run surveillance.yml` pour le retour à la normale.
