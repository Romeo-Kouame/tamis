# Tamis : schéma backend

| | |
|---|---|
| **Version** | 1.0, validée |
| **Date** | 24 décembre 2026 |
| **Documents de référence** | [TRD 1.2](02-TRD.md), [App Flow 1.1](03-APP-FLOW.md) |
| **SQL complet** | [schema.sql](schema.sql) |
| **Document suivant** | Plan d'implémentation |

Ce document explique l'organisation des données et les règles d'accès. En cas d'écart sur un type ou une contrainte, **le fichier SQL fait foi**. C'est aussi la première migration : les changements suivants vont dans `api/migrations/versions/`.

---

## 1. Ce qui est stocké, et où

**Règle principale : aucune valeur issue des fichiers n'est copiée dans PostgreSQL.** Les données restent dans le bucket, ce qui permet de les effacer vraiment au bout de 7 jours. Copiées en base, elles survivraient dans les sauvegardes.

**Une seule exception, demandée par l'utilisateur** : quand il suit une décision, `followups` garde sa note, le nom du groupe visé et quelques moyennes. Sans eux, il n'y aurait rien à comparer le mois suivant, car le premier fichier est effacé. Aucune ligne du fichier n'y entre, et cette table est absente des sauvegardes.

| Lieu | Contenu |
|---|---|
| **PostgreSQL** | Clients, sessions, état des tâches, réponses aux validations, compteurs |
| **Bucket** (dossier local sur le PC) | Fichier d'origine, données nettoyées, exemples avant/après, résultats, exports |

PostgreSQL contient tout de même le nom du fichier, l'objectif et les noms de colonnes cités dans les réponses. L'interface conseille de ne pas y écrire d'information personnelle.

`jobs.file_format` vaut `csv`, `xlsx`, `ods` ou `json` (migration `0010`).

## 2. Vue d'ensemble

```mermaid
erDiagram
  clients  ||--o{ jobs : "lance"
  clients  ||--o{ sessions : "ouvre"
  clients  ||--o{ passkeys : "entre avec"
  clients  ||--o{ notices : "reçoit"
  clients  ||--o{ usage_daily : "consomme"
  clients  ||--o{ recipes : "retient"
  clients  ||--o{ followups : "suit"
  clients  ||--o{ file_tokens : "obtient"
  jobs     ||--o{ job_reviews : "reçoit"
  jobs     ||--o{ file_tokens : "concerne"
  clients  ||--o{ schedules : "planifie"
  clients  ||--o{ letters : "reçoit par e-mail"
  clients  ||--o| second_factors : "se protège avec"
  schedules ||--o{ jobs : "lance"
  jobs     ||--o{ share_comments : "reçoit"
  jobs     ||--o| shares : "est partagée par"
```

`login_failures`, `llm_usage_daily`, `key_requests`, `messages`, `subscribers`, `visitors`, `visits_daily`, `login_codes`, `accounts_daily`, `browser_errors`, `events_daily`, `visits_sources`, `announcements`, `answers_daily`, `answer_votes`, `open_questions`, `mailings` et `status_checks` sont indépendantes.

## 3. Tables

| Table | Une ligne représente | Points importants |
|---|---|---|
| `clients` | Le propriétaire, une clé API **ou** un compte (`owner`, `key`, `account`) | Un seul propriétaire possible, un seul client par e-mail. Une clé a un nom, un quota et une date de révocation ; un compte a une adresse, un quota et un mot de passe haché, facultatif. |
| `sessions` | Une connexion à l'interface | Expire après 12 heures. `lasting` : 90 jours prolongés à chaque visite, un an au plus. La supprimer déconnecte. |
| `login_codes` | Un code de connexion envoyé | Empreinte seulement, essais comptés, une seule utilisation ; absent des sauvegardes |
| `accounts_daily` | Les analyses de tous les comptes pour un jour | Un total, sans adresse. Il ne baisse pas quand un compte est supprimé |
| `login_failures` | Un échec de connexion | Adresse hachée avec une clé secrète, effacée après 24 heures |
| `jobs` | Une analyse | État, étape, options, empreinte du fichier, scores, dates. `reruns` : fois où elle a été refaite, 10 au plus |
| `job_reviews` | Une réponse de validation | Une seule par type : feuille, réunion, types, corrections. Remplacée quand l'analyse est refaite |
| `recipes` | Les choix retenus pour une famille de fichiers | Noms de colonnes, types et réponses ; une fusion n'est gardée que par son empreinte. 20 au plus par client |
| `followups` | Une décision suivie | Note, date d'effet, sens espéré, chiffres de départ (`target`) et mesures (`checks`, 24 au plus). 30 au plus par client. Survit à l'analyse d'origine ; absente des sauvegardes |
| `goals` | Un objectif chiffré | Nom de la colonne, statut suivi, durée, sens et chiffre visé. 20 au plus par client. Aucune valeur du fichier |
| `file_tokens` | Un droit d'envoi ou de téléchargement | Valable 5 minutes, supprimé dès son utilisation |
| `usage_daily` | Les analyses d'un client pour un jour | Sert au quota. Supprimer une analyse ne rend pas de crédit. |
| `llm_usage_daily` | Les appels d'IA d'un jour | Sert à s'arrêter avant le quota de Groq |
| `shares` | Le lien de lecture d'une analyse | Un seul par analyse ; seule l'empreinte du jeton est gardée |
| `key_requests` | Une demande de clé | Nom, e-mail et usage prévu ; une seule par e-mail |
| `messages` | Un message de la page Contact | Nom, e-mail et texte ; absent des sauvegardes |
| `subscribers` | Un inscrit aux nouvelles | Seulement l'e-mail et la date ; absent des sauvegardes |
| `answers_daily` | Un total de réponses de l'assistant | Par jour et par sorte : répondue, inconnue, sans IA. Effacé au bout de 90 jours |
| `answer_votes` | Les votes sur un passage | Par jour, « utile » et « pas utile » ; ni question, ni personne. Effacés au bout de 90 jours |
| `open_questions` | Une question transmise par un visiteur | Texte masqué et raison ; ni nom, ni adresse ; absente des sauvegardes |
| `browser_errors` | Une erreur différente vue sur le site | Message masqué, partie de la page, navigateur, nombre de fois ; ni adresse ni compte ; absente des sauvegardes |
| `events_daily` | Les demandes de clé ou les comptes ouverts d'un jour | Un total : il reste juste quand une demande est effacée ou un compte supprimé |
| `announcements` | Une annonce affichée sur le site | Texte de 160 caractères au plus, lien facultatif, début et fin ; absente des sauvegardes |
| `visitors` | Un visiteur du jour | Empreinte d'adresse qui change chaque jour, illisible sans le secret du serveur |
| `visits_daily` | Le nombre de visites d'un jour | Seul chiffre conservé pour le compteur de l'accueil |
| `visits_sources` | Les visites d'un jour venues d'une famille de sites | Un mot d'une liste fermée (`whatsapp`, `search`…), jamais une adresse |
| `notices` | Un avis à une personne | Sorte (nombre d'analyses, analyse prête, effacement proche, planification, commentaire), lu par cette personne seulement |
| `schedules` | Une feuille relue chaque semaine | Lien chiffré, nom, question, jour, prochaine date, échecs, pause. 3 au plus par compte |
| `letters` | Un e-mail à envoyer | Sorte et analyse ; ni adresse, ni texte. L'adresse n'est lue qu'au départ. Absente des sauvegardes |
| `share_comments` | Un commentaire sous un résultat partagé | Nom et texte ; 50 au plus par analyse, effacés avec ses fichiers ; absente des sauvegardes |
| `mailings` | Une annonce envoyée aux inscrits | Titre, texte, envois réussis et ratés. Une seule en cours à la fois |
| `status_checks` | Un contrôle automatique | Trois réponses par oui ou non : site, serveur, base |
| `second_factors` | La double vérification du propriétaire | Secret chiffré, codes de secours hachés, dernier code utilisé ; absente des sauvegardes |
| `login_tickets` | Un mot de passe juste, en attente du code | Empreinte seulement, 5 minutes |
| `passkeys` | Une clé d'accès | Clé publique seulement, 10 au plus par client ; absente des sauvegardes |
| `passkey_challenges` | Un défi envoyé à un appareil | Empreinte seulement, une seule utilisation, 5 minutes |

**Une seule table `clients`** : une tâche appartient toujours à un client, que ce soit le propriétaire, une clé ou un compte. Les règles d'accès sont donc les mêmes pour tous. Un ami avec deux clés est vu comme deux clients séparés.

### Contenu de `job_reviews.answer`

| Type | Exemple |
|---|---|
| `sheet` | `{"sheet": "Ventes 2025"}` |
| `sheet`, toutes les feuilles | `{"all": true}` |
| `assembly` | `{"mode": "stack"}` ou `{"mode": "join", "option": "0:2=1:0"}` |
| `types` | `{"columns": {"date": "date"}, "sensitive": ["telephone"], "computed": [{"name": "Marge", "formula": "[Montant] - [Coût]"}]}` |
| `corrections` | `{"c1": {"accept": true}, "c2": {"accept": true, "method": "median"}}` |

L'API vérifie chaque réponse avec un modèle strict : colonnes et corrections inconnues refusées.

## 4. Fichiers d'une tâche

Tous les fichiers sont sous `jobs/{id}/`. Leurs noms sont fixes ; le nom d'origine n'est jamais utilisé comme chemin.

| Fichier | Contenu |
|---|---|
| `source` | Fichier d'origine, jamais modifié |
| `source-1`…, `sources.json` | Les autres fichiers d'une même analyse, et leurs noms |
| `raw.parquet`, `import.json`, `clean.parquet` | Données importées et leur description, puis données nettoyées |
| `preview.json`, `corrections.json` | Aperçu, diagnostic et corrections proposées avec exemples |
| `result.json`, `cube.json` | Analyses, décisions, bilan du nettoyage, matrice des liens et échantillon de 400 lignes au plus ; puis cube du tableau de bord |
| `changes.parquet` | Chaque cellule modifiée ou ligne retirée, avec la valeur d'avant |
| `error.json` | Cause d'un échec, telle qu'affichée |
| `clean.csv`, `export.parquet`, `report.pdf`, `slides.pptx`, `journal.json` | Exports. Le CSV est prêt pour Excel en français (point-virgule, virgule décimale) ; une cellule qui commencerait une formule est précédée d'une apostrophe. Le Parquet garde les données exactes. |
| `rows.parquet` | Lignes nettoyées sans les colonnes personnelles, avec leur numéro, leur date et leur heure : la preuve d'un chiffre. Absent des analyses d'avant le 27 décembre 2026 |

## 5. Vie d'une tâche

| De | Vers | Déclencheur |
|---|---|---|
| (création) | `queued` | Fichier accepté |
| `queued` | `running` | Le répartiteur prend la plus ancienne |
| `running` | `awaiting_review` | Une réponse est nécessaire ; `waiting_for` dit laquelle |
| `awaiting_review` | `queued` | Réponse reçue ; reprise à l'étape enregistrée |
| `running` | `completed` ou `failed` | Fin normale, ou erreur avec son code |
| `completed` | `queued` | Analyse refaite avec d'autres réponses. Si elle échoue, elle revient à `completed` avec le résultat d'avant |
| `running` | `queued` | Serveur redémarré pendant le premier essai |
| Tout état | `expired` | Fichiers effacés après 7 jours |

- **Essais** : `attempts` augmente à chaque prise en charge et revient à 0 à chaque pause de validation. Une même partie du traitement est donc essayée 2 fois au maximum.
- **Changement d'état** : toujours conditionné à l'état attendu (`WHERE status = …`). Si aucune ligne ne change, l'API répond `409`.
- **Pas d'interrogation en boucle** : le répartiteur est réveillé par l'API et au démarrage. Sinon, il empêcherait la mise en veille de Railway.

### Création, dans une seule transaction

1. Vérifier l'`Idempotency-Key`. Même demande : renvoyer la tâche existante. Demande différente (`request_hash`) : refuser avec `409`.
2. Augmenter le compteur du jour, seulement s'il est sous le quota. Sinon : `429`. Pour un compte, le total de tous les comptes est compté aussi.
3. Créer la tâche.

Si une étape échoue, tout est annulé, y compris le compteur. Le fichier déjà reçu est alors effacé.

## 6. Authentification

### Propriétaire

1. Le compte est créé en ligne de commande. Le mot de passe est haché avec Argon2id. Un déclencheur refuse que l'application le change.
2. À la connexion, l'API compte les échecs de l'adresse IP. Au-delà de 5 en 15 minutes : `429`.
3. Email inconnu ou mot de passe faux : même message et même durée, grâce à un hachage fictif.
4. En cas de succès, l'API crée un jeton aléatoire de 256 bits. Le navigateur le garde en cookie ; la base n'en garde que l'empreinte.

5. Si la double vérification est active, le mot de passe ne donne qu'un ticket de 5 minutes ; un code du téléphone, ou de secours, ouvre la session.

L'interface étant relayée par Vercel, l'API y voit l'adresse de Vercel. Le relais transmet donc l'adresse du visiteur avec un secret partagé (`RELAY_SECRET`). Sans ce secret, l'adresse transmise est ignorée.

### Comptes

1. L'API crée un code à 6 chiffres et n'en garde que l'empreinte, calculée avec un secret du serveur : la base seule ne permet pas de le deviner.
2. Chaque essai est compté **avant** la comparaison. Au cinquième, le code ne sert plus.
3. Un code juste ouvre une session, puis la personne choisit son mot de passe. Les fois suivantes, l'adresse et le mot de passe suffisent, avec les mêmes contrôles que pour le propriétaire. S'il n'y a pas encore de compte, il est créé dans la même transaction, avec l'accord de la personne. 500 comptes au plus.
4. Une adresse vérifiée par Google suit le même chemin, sans code. Rien de plus n'est gardé : ni nom, ni photo, ni identifiant Google.
5. Bloquer un compte remplit `revoked_at` et supprime ses sessions. Le supprimer efface aussi ses analyses et ses fichiers.

### Clés API

- Format : `tamis_` suivi de 43 caractères aléatoires. Affichée une seule fois.
- La base garde le début de la clé, pour la reconnaître, et son empreinte SHA-256. Un hachage lent est inutile : la clé est aléatoire, pas choisie par un humain.
- Une clé révoquée est refusée dès la requête suivante. Ses analyses restent soumises à l'expiration normale.

## 7. Règles d'accès

### Trois rôles PostgreSQL

| Rôle | Usage | Limites |
|---|---|---|
| **Migration** | Créer et modifier les tables | Jamais utilisé par l'application |
| `tamis_api` | Requêtes faites au nom d'un client | Soumis à la RLS ; ne peut lire aucune empreinte ni mot de passe |
| `tamis_system` | Authentification, file de tâches, purge | Voit toutes les lignes, mais ne peut pas modifier les clés. Ne crée et ne supprime que des comptes |

Au début de chaque transaction, l'API indique le client avec `set_config('app.client_id', …, true)`. **Si elle l'oublie, aucune ligne n'est visible** : l'erreur bloque l'accès au lieu de l'ouvrir.

### Qui peut faire quoi

| Donnée | Propriétaire | Clé API ou compte |
|---|---|---|
| Ses propres analyses | Voir, créer, répondre, supprimer | Voir, créer, répondre, supprimer |
| Analyses des autres | **Rien** | **Rien** |
| Clés | Voir, créer, renommer, changer le quota, révoquer | Voir la sienne |
| Consommation | Voir celle de tous | Voir la sienne |
| Lien de partage de ses analyses | Créer, voir, couper | Créer, voir, couper |
| Comptes | Voir l'adresse et la consommation, changer le quota, bloquer, supprimer | Un compte : voir et supprimer le sien |
| Avis | Lire les siens ; en créer un par un changement de quota | Un compte : lire les siens |
| Planifications, commentaires de ses analyses | Voir, créer, retirer | Un compte : les siens seulement |
| Annonces aux inscrits | Écrire, envoyer, effacer | **Rien** |
| Demandes de clé | Voir, effacer | **Rien** |

**Limite à connaître** : cette séparation est garantie dans l'application. En tant qu'administrateur de Neon et de Railway, le propriétaire garde techniquement accès à la base et aux fichiers. La politique de confidentialité devra le dire aux amis.

La RLS protège contre un oubli dans une requête. Elle ne protège pas d'une prise de contrôle complète du serveur, qui détient les accès des deux rôles.

## 8. Conservation

| Donnée | Durée en ligne |
|---|---|
| Fichiers et résultats dans le bucket | 7 jours |
| Réponses aux validations | 7 jours, effacées avec les fichiers |
| Fiche de l'analyse (nom, objectif, état, scores) | 90 jours |
| Compteurs d'utilisation | 90 jours |
| Sessions et jetons expirés, échecs de connexion | 24 heures au plus après expiration |
| Comptes | Jusqu'à leur suppression, ou un an sans connexion |
| Codes de connexion | 10 minutes utiles, effacés par la purge après un jour |
| Avis | 90 jours |
| Planifications | Jusqu'à leur retrait, ou la suppression du compte |
| Commentaires | 7 jours au plus, effacés avec les fichiers de l'analyse |
| E-mails à envoyer | 30 jours |
| Annonces envoyées aux inscrits | Un an |
| Contrôles du service | 90 jours |
| Double vérification | Jusqu'à son arrêt ; un jour si elle n'est pas confirmée |
| Clés d'accès | Jusqu'à leur retrait, ou la suppression du compte |
| Liens de partage | 1, 3 ou 7 jours, jamais plus que l'analyse |
| Demandes de clé, messages et questions transmises | Jusqu'à la réponse, 60 jours au plus |
| Choix de nettoyage retenus | Jusqu'à leur oubli, ou un an sans servir |
| Décisions suivies | Jusqu'à leur arrêt, ou un an après la dernière mesure |
| Objectifs | Jusqu'à leur retrait, ou un an sans être consultés |
| Erreurs du site | Jusqu'à leur effacement, 30 jours au plus après leur dernière apparition |
| Annonces | Jusqu'à leur retrait, ou 30 jours après leur fin |
| Totaux des demandes et des comptes par jour | Conservés, sans donnée personnelle |
| Inscrits aux nouvelles | Jusqu'à la désinscription |
| Empreintes des visiteurs | Le jour même, effacées à la purge suivante |
| Total des visites par jour, et par origine | Conservé, sans donnée personnelle |
| Sauvegardes chiffrées de la base | 14 jours |

- **Purge quotidienne** : effacer les fichiers, puis passer la tâche en `expired`. Si l'effacement échoue, la tâche reste à purger le lendemain.
- **Fichiers orphelins** : la purge efface aussi les dossiers sans tâche correspondante, s'ils ont plus d'un jour. Elle n'y touche pas si la base ne contient aucun client : c'est le signe d'une base perdue ou pas encore restaurée.
- **Suppression demandée** : arrêt du traitement, effacement des fichiers, puis de la ligne. Une trace peut rester 14 jours dans les sauvegardes.
- **En local** : `expires_at` est vide, donc rien n'expire.

## 9. Index

| Index | Requête servie |
|---|---|
| `jobs_by_client` | Liste paginée, plus récentes en premier |
| `jobs_queue` | Prochaine tâche à traiter |
| `jobs_to_purge` | Tâches dont les fichiers sont à effacer |
| `login_failures_recent` | Échecs récents d'une adresse |
| Index des dates d'expiration | Nettoyage des sessions et jetons |

La liste utilise une pagination par curseur (date et identifiant), stable même si une analyse s'ajoute entre deux pages.

## 10. Ce qui n'a pas de table

| Élément | Raison |
|---|---|
| Limite de 60 requêtes par minute | Gardée en mémoire : un seul serveur, et une écriture par requête serait inutile |
| Corrections, analyses, graphiques | Contiennent des valeurs du fichier : ils restent dans le bucket |
| Journal technique | Géré par Railway |
| Identifiants d'une base PostgreSQL | Jamais enregistrés : ils servent à une seule lecture |
| Prévisions | Dans `cube.json`, avec les autres chiffres |
| Alertes | Prévues en V4 ; ajoutées par migration le moment venu |

## 11. Vérifications effectuées

Le fichier SQL a été exécuté dans PostgreSQL 19 (PGlite), avec 34 contrôles réussis : isolation entre clients, absence d'identité, secrets illisibles, quota arrêté à la 21e demande, double envoi, jeton à usage unique, reprise après validation et purge.

**Sur Neon (25 décembre 2026, PostgreSQL 18.7)** : schéma installé, deux rôles créés sans privilège spécial, 17 contrôles réussis. Parmi eux : 25 demandes simultanées avec un quota de 20 donnent exactement 20 tâches, le même envoi reçu 8 fois en même temps crée une seule tâche, et 6 preneurs simultanés ne prennent jamais deux fois la même. Ces contrôles sont devenus des tests automatiques (`api/tests/`).

## 12. Choix validés le 24 décembre 2026

1. La fiche d'une analyse reste visible **90 jours**, sans ses fichiers.
2. Supprimer une analyse **ne rend pas de crédit** sur le quota du jour.
