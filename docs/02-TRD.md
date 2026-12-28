# Tamis : exigences techniques (TRD)

| | |
|---|---|
| **Version** | 1.2 |
| **Date** | 24 décembre 2026 |
| **Document de référence** | [PRD 1.0](01-PRD.md) |
| **Document suivant** | App Flow |

Les références F1 à F11 renvoient aux fonctionnalités du PRD. Ce document couvre la V1.

---

## 1. Vue d'ensemble

```
 Navigateur du propriétaire        Projets et amis
          |                              |
          v                              |
 Vercel : interface Nuxt (Vue)           |
 + démo statique (F11)                   |
          |                              |
          +--------- HTTPS --------------+
                       |
                       v
 Railway : conteneur Docker
   API FastAPI ---> processus d'analyse (un à la fois)
        |                  |              |
        v                  v              v
 Neon : PostgreSQL   Bucket Railway   Groq (IA)
 comptes, clés,      fichiers         textes seulement
 tâches
```

En local, le même code utilise PostgreSQL dans Docker, un dossier du disque et Ollama. Seule la configuration change.

## 2. Principes

1. **Le moteur est indépendant.** Il ne connaît ni l'API, ni la base, ni l'IA. Il s'utilise et se teste seul.
2. **Le code calcule, l'IA rédige.** Tous les chiffres viennent de DuckDB ou de Python.
3. **Chaque service externe est remplaçable** : IA, stockage et hébergeur sont derrière une interface.
4. **Le minimum de services**, pour respecter 0 FCFA et 0,5 Go de RAM : ni Redis, ni Celery, ni Kubernetes.

## 3. Stack

| Rôle | Choix | Raison | Écarté |
|---|---|---|---|
| Langage du moteur | Python 3.14 | Déjà installé ; dépendances testées sur cette version | |
| Calcul | DuckDB 2.0 | Mémoire plafonnable, débordement sur disque, SQL | pandas : charge tout en RAM |
| Stockage intermédiaire | Parquet | Compact et typé | |
| Lecture Excel | python-calamine | Rapide et léger | openpyxl : plus lent |
| API | FastAPI, Pydantic | Validation et documentation automatiques | Django : trop large |
| Accès à la base | psycopg 3 ; Alembic pour les migrations | Requêtes SQL directes, visibles et peu nombreuses | SQLAlchemy sur le serveur : mémoire en plus, sans besoin réel |
| File de tâches | Table PostgreSQL | Pas de service en plus | Redis et Celery |
| PowerPoint | python-pptx | Vrais graphiques, modifiables ; licence MIT | Images collées : figées et illisibles pour un lecteur d'écran |
| PDF | fpdf2, graphiques dessinés en vectoriel | Pas de dépendance système sous Windows ; léger en mémoire | WeasyPrint : bibliothèques natives |
| Interface | Vue 3 avec Nuxt 4, TypeScript | Choix du propriétaire ; pages publiques générées à l'avance, bon pour la démo et le référencement | Vue seul : ni pages prégénérées ni relais serveur intégrés |
| Graphiques | SVG et moteur Canvas maison (`toile.ts`), `d3-hierarchy` pour les surfaces | Chaque forme garde son identité et glisse d'une disposition à l'autre | Apache ECharts : plus lourd et transitions moins libres |
| Animations | CSS, transitions de Vue, View Transitions, animations du navigateur | Aucune bibliothèque à charger | Motion : 62 Ko pour deux glissements ; GSAP : double emploi |
| Scènes 3D | Three.js, chargé après le texte et seulement si WebGL 2 existe | Seule voie réaliste ; 135 Ko compressés, dans un fichier à part commun aux deux scènes. Celle à trois mesures se charge à la demande. La présence de WebGL 2 est vérifiée hors de la page (Web Worker) et la scène se construit par étapes, pour ne pas figer l'écran | TresJS : inutile pour deux scènes ; repli sur le tamis en Canvas |
| Envoi des codes | nodemailer, par une boîte Gmail | Gratuit, sans nom de domaine ; aucune dépendance en plus | Resend, Brevo : domaine à acheter pour écrire à tout le monde |
| Icônes | Lucide pour Vue | Chaque icône est importée seule | |
| Tests | pytest, Playwright | Moteur et API, puis parcours web | |
| Qualité | Ruff, mypy, ESLint | Vérifications automatiques | |

Les versions exactes sont figées par un fichier de verrouillage (`uv.lock`, `package-lock.json`).

## 4. Services et limites vérifiées

Limites relevées le 24 décembre 2026. Elles peuvent changer.

| Service | Offre gratuite | Conséquence |
|---|---|---|
| [Railway](https://docs.railway.com/pricing/free-plan) | 5 $ par mois, 1 vCPU et 0,5 Go de RAM par service, mise en veille, 1 bucket de 10 Go | Un seul conteneur, une analyse à la fois |
| [Neon](https://neon.com/pricing) | 1 Go par projet, 100 heures de calcul, historique de 6 heures | Sauvegarde à faire nous-mêmes |
| [Vercel](https://vercel.com/docs/functions/limitations) | Corps de requête limité à 4,5 Mo dans les fonctions | Les fichiers vont directement à Railway |
| [Groq](https://console.groq.com/docs/rate-limits) | 100 appels et 200 000 jetons par jour pour `openai/gpt-oss-120b`, relevé sur le compte le 25 décembre | Un seul appel d'IA par analyse |

- **Crédit Railway** : le prix est de 10 $ par Go de RAM et par mois. Un conteneur de 0,5 Go actif en permanence consommerait donc les 5 $ à lui seul, sans compter le processeur. **La mise en veille est indispensable.**
- **Mise en veille** : tout trafic sortant maintient le service éveillé, y compris une connexion ouverte à la base. L'API ferme donc ses connexions après chaque requête, sans pool permanent.
- **Neon plutôt que Supabase** : Supabase met en pause les projets gratuits après une semaine d'inactivité, Neon non.
- **Groq plutôt que Gemini** : l'offre gratuite de Gemini [réutilise les contenus envoyés](https://ai.google.dev/gemini-api/terms) pour améliorer les produits Google. Groq indique [ne pas conserver les données d'inférence par défaut](https://console.groq.com/docs/your-data), sauf journaux temporaires de 30 jours maximum en cas de panne ou d'abus. L'option de non-conservation (ZDR) sera activée.

### Test de mémoire réalisé

Test sur le PC du projet, avec DuckDB limité à 200 Mo et un seul thread. Il couvre l'import, la conversion en Parquet, les statistiques, la recherche de doublons, un graphique et un PDF.

| Fichier | Lignes | Pic de RAM | Durée |
|---|---|---|---|
| CSV de 10 Mo | 109 917 | 151 Mo | 3,7 s |
| Excel de 8,6 Mo | 150 000 | 217 Mo | 4,9 s |

L'API au repos, bibliothèques chargées, occupe environ 89 Mo. Le total d'environ 306 Mo tient dans 0,5 Go. Ce test a été fait sous Windows, avec un processeur plus rapide et un pipeline simplifié.

**Mesures sur Railway (24 décembre 2026, prototype, 0,5 Go et 1 vCPU)** :

| Vérification | Résultat |
|---|---|
| CSV de 10 Mo | 1,9 s |
| Excel de 9,5 Mo | 3,3 à 3,6 s |
| Pic de mémoire du conteneur | 427 à 433 Mo, cache disque compris, aucun arrêt par manque de mémoire |
| Mise en veille | Effective après 12,5 minutes sans appel |
| Réveil | 3,2 s pour le premier appel, puis 0,4 s |

Le pipeline du prototype est simplifié : ces mesures seront refaites avec le vrai moteur.

**Mesures depuis Vercel (24 décembre 2026, <https://tamis-mocha.vercel.app/essai>)** :

| Vérification | Résultat |
|---|---|
| Relais Nuxt vers Railway, service déjà réveillé | 0,5 s |
| Cookie de session | `HttpOnly`, `Secure`, `SameSite=Strict`, invisible pour le JavaScript |
| Envoi direct de 9,4 Mo, du navigateur à Railway | 16,4 s sur la connexion du projet |
| Analyse de 200 200 lignes | 4,9 s, 200 doublons sur 200 retrouvés |
| Jeton absent ou déjà utilisé | Refusé (401) |
| Fichier différent de celui de l'essai | Refusé (422) |
| Origine inconnue | Refusée par CORS |

**Mesures avec Neon (25 décembre 2026)** :

| Vérification | Résultat |
|---|---|
| Offre | Gratuite, PostgreSQL 18, Francfort, historique de 6 heures |
| Connexion depuis Railway, base éveillée | 0,06 à 0,11 s |
| Première réponse, API et base endormies | 4,8 s, dont 1,2 s de connexion à la base |
| Crédit Railway consommé par tous les essais | Environ 0,0025 $, calculé avec les tarifs publics |

Le compte Neon est géré par Vercel : la base `tamis-db` a été créée depuis Vercel et se gère depuis son tableau de bord. Elle n'est pas reliée au projet web, qui ne doit pas accéder aux données. Railway ne reçoit que l'accès `tamis_api`.

L'essai public n'accepte qu'un fichier fictif, reconnu par son empreinte SHA-256, et 60 essais par heure, dont 20 par adresse IP : une classe sur le même réseau partage une seule adresse. Ce compteur est en mémoire : il repart de zéro à chaque redémarrage du service.

**Mesures de l'API finale (25 décembre 2026)**, service `tamis-api`, 0,5 Go et 1 processeur :

| Vérification | Résultat |
|---|---|
| CSV de 47 Ko, de l'envoi au PDF téléchargé | 20 s |
| CSV de 10,3 Mo, de l'envoi au PDF téléchargé | 27 s |
| Excel de 8,1 Mo, analyse seule | 24 s |
| Mémoire maximale relevée par Railway | 304 Mo sur 512 |
| Même envoi répété avec la même `Idempotency-Key` | Une seule analyse |
| Suppression d'une analyse | 13 objets sur 13 effacés du bucket |
| 150 appels avec une adresse falsifiée (`X-Real-IP`) | Bloqués à partir de 120 par minute |
| Journaux | Ni nom de fichier, ni objectif, ni clé |
| Réveil après mise en veille | 6,3 s pour la première réponse, base comprise, puis 0,5 s |

**Deux services Railway** : `tamis-api` est l'API. `api` ne sert qu'à la page `/essai` : il n'accepte que le fichier de l'essai, reconnu à son empreinte, et n'a aucun accès à la base ni aux fichiers.

**Réglages de `tamis-api`** : ils sont posés par l'API de Railway, sans `railway.json`, qui est déprécié. Dockerfile `api/Dockerfile`, contrôle `/health`, 0,5 Go, 1 processeur, mise en veille, région `europe-west4`. À contrôler après chaque changement : sur le prototype, la limite de mémoire et la mise en veille n'avaient pas été appliquées au premier déploiement.

## 5. Organisation du code

```
pipeline/
  docs/              les 6 documents de cadrage
  engine/            moteur Python, sans dépendance à l'API
  api/               FastAPI, tâches, accès, stockage, IA
  web/               interface Nuxt et démo
  datasets/          jeux de test fictifs avec erreurs connues
  .github/workflows/ tests, purge, surveillance, sauvegarde, vitesse
  docker-compose.yml PostgreSQL local
  .env.example       variables attendues, sans valeur secrète
```

## 6. Moteur

### 6.1 Étapes

Chaque étape reçoit et renvoie des objets typés, et écrit son résultat. Une tâche reprend donc après validation sans tout recalculer.

| Étape | Entrée | Sortie |
|---|---|---|
| Import (F2) | Fichier | `raw.parquet` (tout en texte), types proposés |
| Diagnostic (F3) | `raw.parquet` | Problèmes, score de qualité |
| Proposition (F4) | Problèmes | Liste de corrections, avec niveau de risque |
| Nettoyage (F4) | Corrections acceptées | `clean.parquet`, `changes.parquet`, `journal.json` |
| Analyse (F5) | `clean.parquet`, objectif | Résultats numérotés |
| Tableau de bord (F6) | Résultats | Description des graphiques en JSON |
| Décisions (F7) | Résultats | Recommandations et preuves |
| Export (F8) | Tout | CSV, Parquet, PDF, JSON |

Importer tout en texte évite qu'une conversion silencieuse abîme les données, par exemple un code postal `01000` devenu `1000`.

### 6.2 Reproductibilité

- Les lignes reçoivent un numéro d'origine et chaque requête a un tri explicite.
- Tout tirage aléatoire utilise une graine fixe.
- Le résultat enregistre la version du moteur et l'empreinte SHA-256 du fichier.

### 6.3 Score de qualité

| Critère | Poids | Mesure |
|---|---|---|
| Complétude | 40 | Part de cellules remplies |
| Validité | 30 | Part de valeurs conformes au type de leur colonne |
| Cohérence | 15 | Part de catégories sans variante d'écriture |
| Unicité | 15 | Part de lignes non dupliquées |

Les notes sont arrondies vers le bas : 100 signifie sans défaut. Les valeurs aberrantes sont signalées sans baisser le score, car elles peuvent être réelles. La méthode de détection est l'écart interquartile, appliqué aussi aux ordres de grandeur (logarithme) pour les montants, à partir de 20 valeurs.

**Résultats du diagnostic (25 décembre 2026)** :

| Vérification | Résultat |
|---|---|
| 5 jeux fictifs de `datasets/`, 562 erreurs connues | 562 trouvées |
| 25 variantes aléatoires, erreurs plus discrètes | 2 761 trouvées sur 2 811, soit 98 % |
| 15 tableaux sans erreur | Aucune fausse alerte, score de 100 |
| Pire mémoire, conteneur limité à 440 Mo | 171 Mo |
| CSV de 111 335 lignes, import et diagnostic | 5,4 s |
| Excel de 165 000 lignes, import et diagnostic | 13,4 s |

**Limite connue** : une valeur seulement 10 fois trop grande passe inaperçue dans une colonne aux montants très variés. Ces jeux étant fictifs, les résultats sur de vrais fichiers peuvent être moins bons ; ils serviront à compléter les tests.

**Types proposés** : nombre, date, oui/non, catégorie, identifiant, texte. Une colonne reçoit un type si 80 % de ses valeurs le suivent. Un code à zéro initial est un identifiant, jamais un nombre. Un nombre ou une date lisible de deux façons (`1,234`, `03/04/2025`) est signalé comme ambigu.

### 6.4 Règles du nettoyage

- Les lignes touchées et les valeurs de remplacement sont fixées à la proposition : ce qui est accepté est ce qui a été montré.
- Une réponse absente, inconnue ou avec une méthode non proposée est refusée, et rien n'est écrit.
- Si une valeur illisible, une autre unité ou une lecture ambiguë est refusée, la colonne reste en texte : la convertir perdrait des valeurs.
- Le remplissage n'est proposé que jusqu'à 40 % de cases vides, jamais pour une colonne sensible ou un identifiant. Il ignore les doublons et les valeurs inhabituelles. La valeur la plus fréquente n'est proposée que si elle couvre au moins la moitié des cases remplies.
- `changes.parquet` garde chaque texte modifié et chaque ligne retirée. Une simple conversion de type (`12,5` devenu 12.5) figure seulement dans `journal.json`.

Mesure du 25 décembre 2026, sur PC : 154 280 lignes nettoyées en 18 s, mémoire maximale de 103 Mo pour tout le parcours.

### 6.5 Analyses et niveau de confiance

- **Corrélation** : Pearson et Spearman.
- **Comparaison de segments** : écart de moyennes avec intervalle de confiance à 95 %, à partir de 30 lignes par segment.
- **Double vérification** : un écart doit aussi se voir sur les rangs, et une corrélation avec les deux méthodes. Quelques valeurs extrêmes ne suffisent donc pas.
- **Tendance** : pente sur au moins 8 périodes complètes, dont 80 % contiennent des lignes. L'erreur est élargie si les périodes se ressemblent d'une à l'autre.
- **Anomalie** : période que la tendance des autres ne laissait pas prévoir. Toujours présentée comme une piste.
- **Évidences écartées** : colonne calculée à partir de deux autres (montant = quantité × prix), catégorie qui détermine presque toute la valeur, colonnes qui disent la même chose.
- **Données personnelles** : les colonnes signalées sensibles ne sont ni analysées ni affichées dans le tableau de bord.
- **Tests multiples** : correction de Benjamini-Hochberg, pour limiter les fausses découvertes.

| Confiance | Règle (toutes les conditions sont requises) |
|---|---|
| **Élevée** | Qualité d'au moins 85, 200 lignes ou plus, effet d'ampleur au moins moyenne, moins d'une chance sur 1 000 d'être dû au hasard, valeurs inhabituelles vérifiées |
| **Moyenne** | Qualité d'au moins 60, 30 lignes ou plus, effet significatif |
| **Faible** | Autres cas ; présenté comme une piste, pas comme une décision |

**Mesures du 25 décembre 2026** : sur 264 tableaux tirés au hasard, aucune décision de confiance élevée et 5 % de confiance moyenne, ce que prévoit la correction. La première règle, sans le seuil de 1 sur 1 000, donnait une confiance élevée à tort sur 50 tableaux. Un CSV de 116 610 lignes est traité de bout en bout en 15 s sur PC, avec 181 Mo de mémoire.

### 6.6 Cube du tableau de bord

Pour que chaque clic réponde immédiatement, le moteur prépare un **cube** : des sommes et des effectifs déjà regroupés par période et par catégorie, sans aucune ligne d'origine. Le navigateur filtre ce cube sans appeler le serveur.

- **Contenu** : une dimension de temps, 3 catégories au plus et 4 mesures au plus. Au-delà de 12 valeurs, une catégorie est réduite aux 11 principales et à « Autres ».
- **Limite** : 50 000 cases non vides. Au-delà, une catégorie est retirée du cube.
- **Exactitude** : sommes, moyennes et taux se recalculent depuis les sommes et les effectifs. Les médianes et le nombre de valeurs distinctes ne le permettent pas : ils sont dans le résultat, sans filtre.
- **`/query`** : même calcul, fait par le serveur, pour les programmes. Il n'ouvre pas les données : une seule analyse à la fois reste chargée en mémoire.
- **Contrôle** : un test compare des filtres tirés au hasard avec le même calcul fait par DuckDB.
- **Démo** : elle embarque son cube, donc tous ses filtres fonctionnent sans serveur.

Le résultat contient aussi trois éléments que le cube ne permet pas de calculer :

- **Matrice** : corrélation de chaque paire de mesures, avec le nombre de lignes utilisées. Une paire dont une mesure se déduit de l'autre est signalée, pas présentée comme une découverte.
- **Échantillon** : 400 lignes au plus, tirées au hasard, réduites à 6 mesures et aux catégories et périodes du cube. Ni identifiant, ni texte libre, ni donnée personnelle détectée. C'est la seule partie du tableau de bord où figurent des lignes, avec leurs valeurs nettoyées.
- **Nettoyage** : lignes reçues, retirées et gardées, puis problèmes par colonne et par tranche du fichier, avant et après.

Le cube évite aussi de réveiller Railway et de consommer son crédit à chaque filtre.

### 6.7 Comprendre un chiffre

`insight.py` ajoute au cube ce que l'onglet « Comprendre » affiche. Le site n'a plus qu'à l'écrire en phrases.

| Calcul | Règle |
|---|---|
| 80/20 | 6 colonnes au plus, y compris celles qui ont trop de valeurs pour les graphiques ; 40 valeurs gardées. Une perte ne compte pas dans le total |
| Jours et heures | Un total par jour, 1 100 jours au plus. L'heure est relue dans le fichier d'origine, à côté de la date ou dans une colonne d'heures |
| Jour qui se détache | Écart à la moyenne de plus de 2,9 erreurs types, seuil pour sept jours essayés à la fois, et de plus de 10 % |
| Rupture | Un palier explique mieux la série qu'une pente (critère BIC), sur 16 périodes entières au moins. Fausses alertes tenues sous 1 % (Benjamini-Hochberg). Écart d'au moins 15 %, ou 5 points pour une part |
| Cascade, carte, créateur | Calculés dans le navigateur, depuis le cube |

**Contrôle des ruptures** : sur des séries sans rupture, au hasard ou en pente, 0,3 % de fausses alertes au plus avant correction. Un palier net est retrouvé trois fois sur quatre sur 52 semaines, toujours sur 150.

**Les lignes** : `rows.parquet` garde les lignes nettoyées, sans les colonnes personnelles, avec leur numéro dans le fichier. `rows.py` les filtre avec DuckDB, 64 Mo au plus, une lecture à la fois, 200 lignes par réponse. Les noms de colonnes viennent du cube, jamais de la demande. Dans la démo, le navigateur fait la même recherche ; un test compare les deux sur 30 questions. Un résultat partagé ne contient ni ces lignes ni la liste des colonnes.

**Fond de carte** : `scripts/carte.py` réduit à 21 ko les régions de geoBoundaries et les villes de GeoNames, toutes deux sous licence CC BY 4.0. Les noms se comparent sans accent, tiret ni majuscule.

### 6.8 Prévoir, réunir, calculer

**Prévoir** : `forecast.py` prolonge chaque mesure du tableau de bord, sans IA ni bibliothèque de plus. Trois façons, que l'on peut refaire à la main :

| Façon | Calcul |
|---|---|
| Niveau | La moyenne des dernières périodes |
| Mouvement | La pente récente, prolongée de moins en moins fort |
| Saison | Le même moment du cycle d'avant (semaine ou année), corrigé de ce qui a changé |

- **Choix** : chaque façon est essayée sur les mêmes périodes cachées du passé, 5 essais au moins et 60 au plus. La plus simple gagne à égalité (2 %).
- **Marge** : intervalle à 80 %, tiré des erreurs constatées avec la loi de Student. Plus loin n'est jamais plus sûr.
- **Passé nécessaire** : 42 jours, 16 semaines, 12 mois ou 10 ans entiers. Sinon la raison est rendue : `short`, `flat`, `erratic` ou `gaps`.

**Réunir des fichiers** : `assembly.py` prépare un plan à partir des vraies lignes : colonnes communes pour mettre bout à bout, et jusqu'à six croisements. Une colonne ne sert de lien que si elle est unique d'un côté. Le croisement garde toutes les lignes du premier tableau (`LEFT JOIN`), une seule fois chacune. Les valeurs se comparent sans accent, majuscule, espace en trop ni zéro au début d'un nombre. Les limites d'un fichier (colonnes, cellules) valent pour l'ensemble.

**Colonnes calculées** : `formula.py` lit la formule avec sa propre grammaire, vérifie les types, puis écrit le SQL. Le texte de l'utilisateur n'entre jamais dans la requête : les colonnes deviennent `c12`, les textes sont échappés. 300 caractères, 30 niveaux et 20 000 caractères de SQL au plus. Une colonne tirée d'une colonne personnelle l'est aussi. Une colonne et celles dont elle vient ne sont jamais comparées entre elles.

## 7. API

Préfixe `/v1`. Authentification des clients par `Authorization: Bearer <clé>`.

| Méthode et chemin | Rôle |
|---|---|
| `POST /v1/jobs` | Envoyer un fichier, un objectif et un mode ; renvoie `202` et un numéro |
| `GET /v1/jobs` | Lister ses tâches, par pages |
| `GET /v1/jobs/{id}` | État et étape en cours |
| `GET /v1/jobs/{id}/preview` | Aperçu et types détectés |
| `GET /v1/jobs/{id}/corrections` | Corrections proposées |
| `POST /v1/jobs/{id}/decisions` | Feuille choisie, types corrigés, corrections acceptées ou refusées, et choix à retenir (`remember`) |
| `GET /v1/jobs/{id}/recipe`, `DELETE /v1/recipes/{id}` | Réponses retenues d'un fichier semblable, ou `null` ; les oublier |
| `GET /v1/jobs/{id}/result` | Résultat JSON |
| `GET /v1/jobs/{id}/dashboard` | Cube du tableau de bord (section 6.6) |
| `POST /v1/jobs/{id}/query` | Chiffres du cube, filtrés par le serveur |
| `GET /v1/jobs/{id}/files/{type}` | Télécharger un export |
| `POST /v1/jobs/{id}/questions` | Répondre à une question en français, par un calcul sur le cube |
| `POST /v1/jobs/{id}/compare` | Comparer à une analyse de référence |
| `POST`, `GET`, `DELETE /v1/jobs/{id}/share` | Créer, voir ou couper le lien de lecture |
| `DELETE /v1/jobs/{id}` | Supprimer la tâche et ses fichiers |
| `GET /v1/me` | Son accès et sa consommation du jour |
| `POST /v1/keys`, `GET /v1/keys`, `PATCH /v1/keys/{id}`, `DELETE /v1/keys/{id}` | Gérer les clés (propriétaire) |
| `POST /v1/file-tokens` | Jeton à usage unique pour un envoi ou un téléchargement (propriétaire et comptes) |
| `POST /v1/session`, `DELETE /v1/session` | Connexion par mot de passe (propriétaire et comptes), déconnexion (tous) |
| `POST /v1/password` | Choisir ou changer son mot de passe (comptes) |
| `POST /v1/accounts/{id}/quota` | Changer le nombre d'analyses par jour d'un compte (propriétaire) |
| `/v1/notices` | Avis d'un compte : les lire, les marquer comme lus, choisir l'e-mail |
| `POST /v1/codes`, `POST /v1/codes/check` | Créer un code de connexion, puis le vérifier : seul le relais du site peut les appeler |
| `DELETE /v1/me` | Supprimer son compte, ses analyses et ses fichiers (comptes) |
| `GET /v1/accounts`, `POST /v1/accounts/{id}/block`, `DELETE /v1/accounts/{id}` | Voir, bloquer ou supprimer un compte (propriétaire) |
| `GET /v1/key-requests`, `DELETE /v1/key-requests/{id}` | Lire et effacer les demandes de clé (propriétaire) |
| `GET /v1/messages`, `DELETE /v1/messages/{id}`, `GET /v1/subscribers` | Lire et effacer les messages, lire les inscrits aux nouvelles (propriétaire) |
| `GET /v1/browser-errors`, `DELETE /v1/browser-errors/{id}` | Lire et effacer les erreurs vues par les visiteurs (propriétaire) |
| `GET /v1/overview?days=30` | Tableau de bord : totaux par jour, ce qui attend, parcours, santé (propriétaire) |
| `GET /v1/announcements`, `POST /v1/announcements`, `DELETE /v1/announcements/{id}` | Lister, afficher ou retirer une annonce (propriétaire) |
| `GET /v1/assistant`, `DELETE /v1/open-questions/{id}` | Réponses comptées, votes et questions transmises (propriétaire) |
| `POST /v1/browser-errors`, `/v1/votes`, `/v1/open-questions`, `/v1/shared`, `/v1/demo/questions`, `/v1/key-requests`, `/v1/messages`, `/v1/subscribers`, `/v1/unsubscribe`, `/v1/visits` ; `GET /v1/visits`, `/v1/announcements/current` | Pages publiques : seul le relais du site peut les appeler |
| `GET /health` | État du service |
| `POST /v1/followups`, `GET /v1/followups`, `DELETE /v1/followups/{id}` | Suivre une décision, lister ses suivis, en arrêter un |
| `POST /v1/jobs/{id}/rows` | Les lignes derrière un chiffre, et ce chiffre recalculé (section 6.7) |
| `POST /v1/jobs/{id}/followups` | Mesurer les décisions suivies avec cette analyse |
| `POST /v1/google` | Ouvrir une session avec une adresse vérifiée par Google : seul le serveur du site peut l'appeler, le relais la refuse au navigateur |
| `/v1/passkeys`, `/v1/entry`, `DELETE /v1/sessions` | Clés d'accès, ce qui ouvre le compte, fermeture des autres sessions |
| `POST /v1/sheets` | Lire une feuille Google Sheets publique, rendue en CSV |
| `POST /v1/jobs/{id}/formulas` | Essayer des colonnes calculées, sans rien enregistrer |
| `POST /v1/jobs/{id}/rerun` | Refaire une analyse terminée avec d'autres réponses |
| `GET`, `POST /v1/goals`, `DELETE /v1/goals/{id}` | Lister, fixer ou retirer un objectif |
| `GET`, `POST /v1/schedules`, `POST /v1/schedules/{id}/pause`, `DELETE /v1/schedules/{id}` | Lister, créer, suspendre ou retirer une analyse planifiée |
| `GET`, `POST /v1/jobs/{id}/comments`, `DELETE /v1/jobs/{id}/comments/{id}` ; `POST /v1/shared/comments` | Commentaires d'un résultat partagé ; le dernier vient du relais |
| `GET`, `POST /v1/mailings`, `DELETE /v1/mailings/{id}` | Annonces aux inscrits (propriétaire) ; les lots partent par le serveur du site |
| `GET /v1/second-factor`, `POST …/start`, `/confirm`, `/stop`, `POST /v1/session/second` | Double vérification du propriétaire |
| `GET /v1/status` ; `POST /v1/maintenance/checks`, `/v1/maintenance/schedules` | État du service ; contrôles et planifications, appelés par GitHub Actions |
| `POST /v1/postgres/tables`, `POST /v1/postgres/table` | Lister les tables d'une base, puis en lire une, rendue en CSV |

- **États d'une tâche** : `queued`, `running`, `awaiting_review`, `completed`, `failed`, `expired`.
- **Attente** : avec `awaiting_review`, le champ `waiting_for` précise ce qui est attendu : `sheet`, `assembly`, `types` ou `corrections`.
- **Double envoi** : l'en-tête `Idempotency-Key` renvoie la tâche existante.
- **Erreurs** : format unique avec code, message lisible et identifiant de requête.
- **Filtres** : seuls les colonnes et opérateurs connus sont acceptés, valeurs passées en paramètres. Aucun SQL libre.

### Exécution des tâches

1. L'API enregistre le fichier et ajoute la tâche dans PostgreSQL.
2. Un répartiteur prend la plus ancienne (`FOR UPDATE SKIP LOCKED`) et lance **un processus séparé**, ce qui libère la mémoire à la fin.
3. Le processus est arrêté après 4 minutes, avant la mise en veille possible du service (5 à 10 minutes sans trafic sortant).
4. Au démarrage, les tâches interrompues sont relancées une fois, puis marquées en échec.

Le processus d'analyse ne reçoit aucun secret : ni adresse de base, ni clé. Un fichier piégé n'y trouverait rien.

**Mesures du 25 décembre 2026** (conteneur Docker, 0,5 Go, 1 processeur, vrai moteur) :

| Vérification | Résultat |
|---|---|
| CSV de 10,3 Mo, 98 472 lignes | 22 s de l'envoi au rapport, 239 Mo au pic |
| Excel de 8,1 Mo, 150 000 lignes | 35 s, 331 Mo au pic |
| 3 envois de 10 Mo en même temps | Tous acceptés, aucun arrêt par manque de mémoire |
| Serveur coupé pendant une analyse | Les 3 analyses se terminent après le redémarrage |

## 8. IA

| | En ligne | En local |
|---|---|---|
| Fournisseur | Groq | Ollama |
| Modèle | `openai/gpt-oss-120b`, réflexion moyenne | `qwen2.5:3b` |
| Réponse | Schéma JSON strict | Schéma JSON |

**Un seul appel par analyse.** Il était prévu d'en faire deux (planifier, puis rédiger). L'offre gratuite de Groq ne permet plus que 100 appels par jour : un seul appel double le nombre d'analyses expliquées. L'IA classe les constats selon l'objectif et rédige leurs explications en même temps.

| L'IA reçoit | L'IA ne reçoit pas |
|---|---|
| L'objectif | Les lignes du fichier |
| Le nom et le type des colonnes non sensibles | Les colonnes sensibles, nom compris |
| Chaque constat, avec son sens (hausse, baisse) et sa confiance | Les noms de catégories et tous les chiffres |

Un titre de colonne qui ressemble à une donnée (email, numéro) n'est pas envoyé non plus.

**Protections** :
- Les valeurs sont remplacées par des repères (`{{r12}}`). L'IA les place dans ses phrases, puis le code met les valeurs calculées.
- Un texte est rejeté s'il contient un autre nombre, en chiffres ou en lettres, un repère inconnu, un lien web, le sens contraire du constat, ou s'il ne cite rien de précis. Une corrélation présentée comme une cause est rejetée aussi. Le texte standard reste alors en place.
- Le constat, la preuve et le niveau de confiance sont toujours écrits par le code. L'IA ajoute une explication, une action et une réponse à l'objectif.
- L'IA passe après tous les calculs : elle ne peut changer aucun chiffre. Elle peut changer l'ordre des décisions, à confiance égale seulement.
- Les noms de colonnes et l'objectif sont traités comme des données non fiables. L'IA n'a accès à aucun outil.
- Délai de 20 secondes, un nouvel essai, puis textes standards. Avec Ollama : 150 secondes, sans nouvel essai.
- Arrêt à 90 appels ou 180 000 jetons par jour, avant les limites de Groq.
- La clé reste dans le serveur. Le processus qui lit les fichiers ne la reçoit pas : il pose sa question au serveur, une fois au plus.
- Le journal garde la durée, les jetons et le motif d'échec, jamais les textes.

**Limite connue** : ces contrôles garantissent les chiffres et le sens, pas la pertinence du conseil. Un petit modèle peut rester banal.

**Comparaison des modèles locaux** (25 décembre 2026, PC sans carte graphique, une même question) :

| Modèle | Durée | Texte |
|---|---|---|
| `qwen2.5:3b` | 52 s | Juste et direct. Retenu. |
| `phi4-mini` | 141 s | Ajoute des suppositions absentes des données |

### Assistant du site

`POST /v1/questions`, réservé au relais du site (absent de la documentation publique).

- Modèle `openai/gpt-oss-20b` : Groq compte chaque modèle à part (vérifié sur le compte le 25 décembre), l'assistant ne prend donc rien au quota des analyses. Son compteur est séparé (`groq-assistant`), avec les mêmes plafonds.
- La réponse arrive au fur et à mesure (`text/event-stream`), en quatre étapes : `found` (titres des passages trouvés), `kept` (passages utilisés), `text` (morceaux du texte), `done` (réponse complète, qui fait foi). Le relais du site les transmet sans les retenir.
- L'IA écrit d'abord les numéros de ses sources, puis son texte. Le serveur vérifie les sources avant d'envoyer un seul mot : sans source valable, rien ne s'affiche.
- Le texte est limité à 900 caractères et part mot par mot. S'il contient une adresse web ou devient trop long, l'envoi s'arrête avant ce mot et le début déjà affiché est retiré.
- Groq ne permet pas de combiner envoi progressif et schéma JSON strict (documentation relue le 26 décembre) : ce format texte remplace le schéma. Les analyses, elles, gardent le schéma strict.
- 30 questions par heure et par adresse IP, 300 caractères par question, trois échanges de contexte.
- **Questions de suite** : `done` contient jusqu'à deux questions, écrites à la main dans les fiches. Ce sont celles des passages trouvés et non utilisés. Aucun appel de plus à l'IA.
- **Votes** : `POST /v1/votes` compte « Utile » ou « Pas utile » sur la première source citée. Un nom absent de l'index est refusé : la table ne peut pas recevoir de texte libre. 30 votes par heure et par adresse IP.
- **Questions transmises** : `POST /v1/open-questions`, 5 par heure et par adresse IP, 300 en attente au plus. E-mails, liens et numéros de 8 chiffres ou plus sont masqués avant l'écriture.
- **Voix** : `SpeechRecognition` du navigateur, en français. Rien ne passe par nos serveurs, et aucun service payant n'est ajouté. L'en-tête `Permissions-Policy` ouvre le micro au site seulement.
- IA absente ou quota épuisé : les passages trouvés s'affichent seuls, et les questions fréquentes marchent toujours.

### Recherche dans la documentation (RAG)

Le code est dans `api/src/tamis_api/rag/`.

```mermaid
flowchart LR
  D[Documents] --> C[Passages] --> I[(Index)]
  Q[Question] --> M[Recherche par mots] --> F[Fusion]
  Q --> S[Recherche par sens] --> F
  I --> M
  I --> S
  F -->|8 passages| G[IA] --> R[Réponse et sources]
```

1. **Découpage.** Des fiches courtes (`connaissances.md`), cinq documents du projet et deux pages légales sont coupés à leurs titres, en passages de 1 100 caractères au plus.
2. **Questions types.** Une IA écrit d'avance cinq questions auxquelles chaque passage répond. Un visiteur demande « ça coûte combien ? » alors que la documentation dit « gratuit ».
3. **Recherche par mots** (BM25) : elle retrouve les termes précis, comme « Parquet ».
4. **Recherche par sens** (vecteurs de 128 nombres) : elle rapproche « effacer » et « supprimer ». Les vecteurs viennent de `potion-multilingual-128M` (licence MIT), réduit de 512 à 4,5 Mo en gardant le vocabulaire français.
5. **Fusion** des deux classements par rang (RRF), puis envoi des 8 meilleurs passages à l'IA.

- **Pourquoi pas de base vectorielle ?** Tamis n'en utilise pas : l'index tient dans un fichier de 300 Ko et une recherche prend quelques millisecondes. Avec des milliers de documents, il faudrait en ajouter une, par exemple l'extension `pgvector` de PostgreSQL.
- **À relire quand une fonction, une limite ou une condition change** : `connaissances.md` et les questions fréquentes de `web/app/utils/questions.ts`. Ensuite, `uv run --env-file .env.production scripts/rag.py questions`. Un test échoue si l'index n'est plus à jour.

#### Mesures de la recherche

Le 28 décembre 2026, sur 241 passages. La bonne source est-elle parmi les 8 passages donnés à l'IA ?

| Recherche | 52 questions de réglage | 32 questions de contrôle |
|---|---|---|
| Par mots seulement | 94 % | 91 % |
| Par sens seulement | 79 % | 56 % |
| Les deux | 96 % | 91 % |

Le jeu de contrôle a été écrit avant les réglages. Il sert d'alerte : cinq fois, des textes neufs l'ont fait descendre sous 90 %. Les deux premières, ils ont été rangés dans leurs propres sections, puis la fusion a été réglée de nouveau, sur le premier jeu seulement. La troisième, à 88 %, les réglages n'ont pas bougé : cinq fiches ont été réduites à trois, une section du guide de l'API a rejoint sa voisine, et les listes datées de choix de design ont quitté l'index. Le contrôle est remonté à 91 %, mais il a donc guidé cette mise en ordre : il est un peu moins indépendant qu'avant. La quatrième, à 88 % encore, deux fiches ont repris les mots des visiteurs et les réglages ont été choisis de nouveau sur le premier jeu : le titre compte quatre fois. Le contrôle n'a servi qu'à vérifier, trois fois. La cinquième, à 88 % toujours, la pénalité des longs passages a été relevée sur le premier jeu, sans effet sur le second. L'IA lit donc 8 passages au lieu de 7, parce que la documentation a grandi de moitié : environ 300 jetons de plus par question. Les fiches écrites pour les visiteurs comptent un peu plus que les documents techniques. Sur une documentation aussi courte, les deux recherches réunies font un peu mieux que les mots seuls sur le premier jeu (une question de plus) et aussi bien sur le second. Elles restent réunies pour les questions dont aucun mot ne figure dans la documentation. Le plus gros gain vient des questions types : à 5 passages, de 73 % à 84 % pour la recherche par mots, mesuré avec les 145 passages précédents. Commande : `uv run scripts/rag.py mesurer --controle`.

#### Mesures des réponses

Trouver le bon passage ne suffit pas : l'IA peut mal le lire. Trente questions posées à la vraie IA, avec pour chacune les faits que la réponse doit contenir et ceux qu'elle ne doit jamais contenir (`api/tests/assistant_reponses.json`). La note est donnée par du code, pas par une autre IA. Commande : `uv run --env-file .env.production scripts/rag.py reponses`, environ 15 minutes à cause des limites de Groq.

Le 28 décembre 2026 : **28 réponses justes sur 30**. Les cinq questions hors sujet, dont une tentative de détourner la consigne, ont toutes été refusées. Mesure faite avant l'ajout des fiches sur les planifications, les e-mails et l'anglais ; à refaire.

- Les deux ratées venaient de la recherche : « Qui a fait ce site ? » et « Comment montrer le résultat à mon patron sans lui donner mon compte ? » n'avaient pas reçu la bonne fiche. Les deux fiches ont été complétées, et ces deux questions, reposées, ont reçu une réponse juste. Les 28 autres n'ont pas été reposées après cette correction.
- Le jeu a donc servi à corriger : il est maintenant une alerte, pas une preuve indépendante.
- La note porte sur les faits attendus. Elle ne vérifie pas chaque phrase : une réponse notée juste peut contenir un détail maladroit.

### Questions sur un résultat

Le moteur (`ask.py`) reconnaît seul les colonnes, les catégories, les dates et l'ordre demandé, puis calcule sur le cube. L'IA n'intervient que s'il reste un doute : elle choisit une mesure et un regroupement dans une liste fermée, sans jamais voir un chiffre. Les catégories reconnues dans la question sont masquées avant l'envoi. 20 appels par heure et par client, puis la réponse est « je n'ai pas compris ».

## 9. Sécurité

| Sujet | Mesure |
|---|---|
| Clés API | 256 bits aléatoires, préfixe visible `tamis_`, seule l'empreinte SHA-256 est stockée |
| Mot de passe | Argon2id, un calcul à la fois pour ménager la mémoire. Celui du propriétaire se crée et se change en ligne de commande seulement, ce que la base impose aussi. Celui d'un compte : 10 caractères au moins, l'ancien est demandé pour le changer, sauf dans le quart d'heure qui suit une connexion |
| Code de connexion | 6 chiffres, 10 minutes, une seule utilisation, 5 essais. Empreinte calculée avec un secret absent de la base. Par heure : 5 codes par adresse e-mail, 10 codes et 30 vérifications par adresse IP. En tout, 200 codes par jour |
| Réponse à une demande de code | Toujours la même : elle ne dit ni si l'adresse a un compte, ni si c'est celle du propriétaire |
| Session | Cookie `HttpOnly`, `Secure`, `SameSite=Strict`, 12 heures pour le propriétaire ; pour un compte, 90 jours prolongés à chaque visite, un an au plus, ou le temps d'ouverture du navigateur s'il ne veut pas rester connecté. Révocable côté serveur. Bloquer un compte coupe ses sessions |
| Connexion | 5 essais par quart d'heure et par adresse IP, 20 par adresse e-mail, message unique ; cookie accepté seulement s'il vient du relais. Un changement de mot de passe ferme les sessions, même celles en cours d'ouverture |
| Limites par adresse | Un abonné IPv6, qui dispose de milliards d'adresses, compte pour un seul visiteur |
| Isolation | RLS sur les tables ; l'API utilise deux rôles PostgreSQL limités, non propriétaires des tables |
| Envoi | Un fichier à la fois et 60 par heure pour chaque clé, y compris les fichiers refusés |
| Fichiers | Limite appliquée pendant l'envoi, contenu réel vérifié. Excel : seule sa compression habituelle est acceptée, taille décompressée mesurée par petits morceaux et plafonnée à 100 Mo, 3 millions de cases au plus pour toutes les feuilles, où qu'elles soient rangées, positions lues par un vrai lecteur XML, nom de fichier jamais utilisé comme chemin |
| Mémoire | Chaque analyse tourne dans un processus à part, que Linux arrête avant l'API si la mémoire manque. Il ne reçoit aucun secret et ne peut pas lire la mémoire de l'API |
| DuckDB | Accès aux fichiers externes et installation d'extensions désactivés après l'import |
| Export CSV | Cellules texte qui pourraient être une formule neutralisées : début par `=` ou `@`, ou par `+` ou `-` suivi d'un calcul. « +225 07… » et « -5 kg » restent tels quels |
| Pages du site | Politique de contenu : seuls les scripts prévus à la construction s'exécutent, reconnus à leur empreinte |
| Page `/docs` de l'API | Scripts extérieurs figés à une version et vérifiés par empreinte, car on y colle sa clé |
| Lien partagé | Jeton de 256 bits, dont seule l'empreinte est gardée. Placé après `#`, il n'apparaît dans aucune adresse envoyée, ni dans les journaux. Il s'arrête au plus tard avec l'analyse. Les colonnes dont les valeurs seront lisibles sont listées avant la création. Le serveur retire du résultat partagé tout ce que la page n'affiche pas, et les valeurs citées par les corrections |
| Demande de clé | Accord exigé par le serveur, piège à robots, 3 demandes par heure et par adresse, 100 en attente au plus |
| Contact et nouvelles | Mêmes protections : 3 messages et 6 inscriptions par heure et par adresse, 200 messages et 5 000 inscrits au plus. L'inscription et la désinscription répondent toujours la même chose : elles ne disent à personne qui est inscrit |
| Présentation PowerPoint | Chaque graphique contient un petit classeur : une valeur qui commence par « = » y reste un texte, jamais une formule ni un lien |
| Erreurs des visiteurs | 20 signalements par heure et par adresse, 200 erreurs différentes au plus. Le serveur masque les textes cités, les adresses et les longs nombres. L'e-mail d'alerte ne contient qu'un nombre, car son ticket est public. Les plans du code (« source maps ») ne sont pas publiés |
| Choix retenus | Des noms de colonnes et des réponses. Une fusion cite des valeurs : seule son empreinte, calculée avec un secret absent de la base, est gardée |
| Journaux | Identifiants et durées seulement, jamais de données ni de clés |
| Dépendances | Alertes et mises à jour automatiques par Dependabot |

**Revue du 25 décembre 2026** : droits, fichiers piégés, secrets, en-têtes, CORS et dépendances. Trois défauts corrigés : un classeur de 1 Ko pouvait bloquer l'API pendant des heures, un autre remplir sa mémoire, et certaines formules passaient dans l'export CSV. Reste une alerte sur Pillow (CVE-2026-137940), sans correctif publié : elle concerne `ImageMath`, que Tamis n'utilise pas.

**Deuxième revue, le même jour**, avec la méthode de l'outil `security-audit-skill` de Cloudflare, sans ses relecteurs indépendants. Trois points renforcés : le serveur de l'essai gardait des accès inutiles à la base et aux fichiers, une colonne de noms non reconnue pouvait être partagée sans avertissement, et le programme qui lit les fichiers aurait pu lire les secrets de l'API.

**Audit complet, le même jour**, avec cet outil : une cinquantaine de relecteurs automatiques indépendants, chaque constat contrôlé par un second relecteur. Il a trouvé ce que les deux premières revues avaient manqué. Corrigé, avec un test pour chaque défaut du serveur :

- un résultat partagé par un lien contenait des valeurs citées par les corrections, même tirées d'une colonne personnelle ;
- quatre classeurs piégés contournaient les limites de taille ;
- une seule clé pouvait occuper toutes les places d'envoi ou toute la file d'attente ;
- une formule avec un espace avant sa parenthèse passait dans l'export CSV ;
- plus légers : colonnes « Nom du client » non reconnues comme personnelles, conversation gardée après une déconnexion, limites par adresse trop souples en IPv6.

Accepté pour l'instant : les sauvegardes sont chiffrées, mais pas signées (il faudrait déjà avoir accès au stockage privé pour en glisser une fausse) ; plusieurs adresses réunies peuvent remplir la file des demandes de clé ou épuiser la part d'IA ouverte aux visiteurs, sans effet sur les clients ; un tableur réglé sur la virgule peut lire comme formule la fin d'une cellule de `donnees-propres.csv`, prévu pour le point-virgule.

**Session et domaines** : Vercel et Railway sont sur des domaines différents. Une route serveur Nuxt relaie donc les appels ordinaires vers l'API, et le cookie reste sur le domaine de l'interface. Pour envoyer ou télécharger un fichier, l'interface obtient un jeton à usage unique valable 5 minutes, puis échange directement avec Railway, car les fonctions Vercel limitent les requêtes et les réponses à 4,5 Mo. CORS n'autorise que le domaine de l'interface.

### Envoi des codes

1. Le site demande un code à l'API. Elle le crée, garde son empreinte et le rend **au serveur du site**, jamais au navigateur.
2. Le serveur du site l'envoie par e-mail. Railway bloque l'envoi d'e-mails sur son offre gratuite ; [Vercel l'autorise](https://vercel.com/kb/guide/serverless-functions-and-smtp) sur les ports 465 et 587.
3. Le message contient aussi un lien qui évite de recopier le code. Le code y est placé après le dièse : ni Vercel ni aucun journal ne le voit. Le lien seul n'ouvre rien, il faut encore toucher un bouton : un antivirus qui visite les liens n'use pas le code.
4. L'e-mail part d'une boîte Gmail, avec un « mot de passe d'application » : il se révoque sans changer le mot de passe de la boîte.

- **Réglage** : `NUXT_COURRIER_ADRESSE` et `NUXT_COURRIER_MOT_DE_PASSE`, saisies dans Vercel par le propriétaire. `NUXT_COURRIER_HOTE` et `NUXT_COURRIER_PORT` ne changent que pour les essais. Sans ces variables, les inscriptions sont fermées et la page de connexion ne propose que d'entrer.
- **Limites** : Gmail accepte quelques centaines d'envois par jour ; Tamis s'arrête à 200. Un code peut arriver dans les indésirables, ce que l'écran rappelle.
- **Avis** : le changement du nombre d'analyses part par la même boîte, vers la seule personne concernée. Ce message porte un lien pour ne plus en recevoir. S'il échoue, l'avis reste dans l'espace et le propriétaire le voit écrit.
- **Pas de lien de désinscription** dans le message du code : il ne part que lorsqu'une personne demande un code. Il l'explique et ne contient aucune publicité.
- **Limite acceptée** : quelqu'un peut demander des codes pour l'adresse d'un autre, 5 par heure au plus. Il ne peut pas les lire.
- **Dépendance** : nodemailer est figé à une version éprouvée plutôt qu'à la toute dernière.

### Clé d'accès

WebAuthn, vérifié par la bibliothèque `webauthn`. L'empreinte, le visage ou le code de l'appareil sont toujours exigés. Chaque défi est à usage unique et dure 5 minutes. Le serveur ne garde que la clé publique. Elle est liée au domaine : elle ne marche pas sur un site qui imite Tamis. Le propriétaire ne peut en ajouter une que dans le quart d'heure qui suit son mot de passe.

### Entrée par Google

OpenID Connect par le serveur du site, avec `state`, `nonce` et PKCE. Seules les adresses gérées par Google (Gmail, messagerie d'entreprise) entrent directement ; les autres passent par un code.

1. `/api/google/depart` crée `state`, `nonce` et la preuve PKCE, les garde dix minutes dans un cookie chiffré, puis envoie la personne chez Google.
2. `/api/google/retour` vérifie `state`, échange le code contre un jeton directement auprès de Google, puis contrôle émetteur, destinataire, expiration, `nonce` et `email_verified`.
3. L'adresse vérifiée reste dans le cookie chiffré. La page termine l'entrée par `POST /api/v1/google`, ce qui laisse le temps au serveur d'analyse de se réveiller et à la personne d'accepter les règles.

- **Réglage** : `NUXT_GOOGLE_ID` et `NUXT_GOOGLE_SECRET`, saisies dans Vercel par le propriétaire. Sans elles, le bouton est caché. `NUXT_SITE` donne l'adresse de retour ; elle ne vient jamais de la demande.
- **Le propriétaire** n'entre jamais par Google : mot de passe ou clé d'accès seulement.

**Quotas** : 20 analyses par jour et par clé, 5 par compte et 30 pour tous les comptes réunis. Le propriétaire peut donner de 1 à 100 analyses par jour à un compte ; ce qu'il accorde au-delà de 5 s'ajoute à la limite commune. S'y ajoutent 60 requêtes par minute, 5 tâches en attente au total, dont 3 par client.

### Lien Google Sheets et formats

- Le lien n'est jamais suivi tel quel : `links.py` en tire l'identifiant et l'onglet, puis reconstruit l'adresse d'export chez Google. Seules les redirections vers `docs.google.com` et `*.googleusercontent.com` sont suivies, en HTTPS, quatre au plus. 10 Mo, 25 secondes, 30 lectures par heure et par client. Le lien et la feuille ne sont pas gardés.
- `.ods` : même contrôle que `.xlsx` avant l'ouverture. Les cellules et les lignes « répétées » comptent toutes, et une archive qui contient deux classeurs est refusée.
- `.json` : une liste d'objets ou de lignes, seule ou sous une clé, ou un objet par ligne. Le nombre de valeurs est compté avant la lecture. Les nombres restent tels qu'ils sont écrits.

### Lecture d'une base PostgreSQL

- **Adresse** : résolue une fois, puis imposée à la connexion. Le nom ne peut plus mener ailleurs entre les deux. Seules les adresses d'Internet sont acceptées : jamais celles du réseau de Railway.
- **Chiffrement** : certificat vérifié (`verify-full`). Si l'autorité est inconnue, l'utilisateur peut continuer en connaissance de cause : la connexion reste chiffrée, et le mot de passe n'est jamais envoyé en clair (`scram-sha-256` exigé).
- **Lecture** : transaction en lecture seule, table et colonnes choisies dans la liste rendue par la base, aucune requête écrite par l'utilisateur. 10 Mo, 25 secondes, une lecture à la fois.
- **Isolation** : la connexion se fait dans un processus séparé, sans aucun secret du serveur, arrêté après 45 secondes.
- **Identifiants** : reçus dans le corps d'une requête directe à l'API, jamais écrits en base, dans les journaux ni dans le navigateur.

### E-mails, planifications et annonces

- **Qui envoie** : Railway n'ouvre pas de liaison vers une messagerie. L'API écrit la lettre en base, puis appelle `/api/courrier` sur le site avec `RELAY_SECRET`. Trois essais sur deux jours, puis abandon.
- **Plafonds** : la boîte gratuite sert à tout. 200 codes, 150 lettres et 100 annonces par jour au plus.
- **Contenu** : ni nom de fichier, ni objectif, ni résultat. Le lien demande de se connecter.
- **Planifier** : GitHub Actions appelle l'API chaque nuit, après la purge, et recommence tant qu'il reste des feuilles dues. 60 planifications en tout. Une feuille illisible trois semaines de suite, ou 60 jours sans visite, suspendent la planification, et un avis le dit.
- **Lien gardé** : chiffré avec une clé du serveur. Seuls les liens Google Sheets sont acceptés : garder les identifiants d'une base serait plus risqué.
- **Annonces** : par lots de 5. Chaque inscrit est marqué avant l'envoi : une page rechargée ne lui écrit pas deux fois. Les adresses ne vont jamais au navigateur.

### Double vérification

- **Code** : TOTP (RFC 6238), une période de 30 secondes, une d'écart acceptée. Un code déjà utilisé est refusé.
- **Ordre** : le mot de passe juste ne donne pas de session, mais un ticket de 5 minutes. Le code ouvre la session. Clé d'accès, elle, vaut déjà deux preuves et n'en demande pas d'autre.
- **Stockage** : secret chiffré avec une clé du serveur, codes de secours hachés, 8 codes faux en 15 minutes au plus.
- **Téléphone perdu** : un code de secours, puis `uv run --env-file .env.production tamis-admin sans-double-verification`.

### Version anglaise

- **Une seule source** : à la compilation, chaque texte des pages traduites devient un appel au dictionnaire `web/app/langue/en.ts`. Le français reste écrit dans les pages.
- **Rien d'oublié** : les pages anglaises sont écrites à la construction. Un texte sans traduction arrête la construction, et un test liste ceux qui manquent.
- **Poids** : le dictionnaire ne se charge que sous `/en`.

### Application installée

`sw.js` ne garde qu'une page, celle qui dit qu'il n'y a pas de réseau. Aucun fichier, résultat ni réponse du serveur n'est mis en réserve : une page ouverte vient toujours du site.

## 10. Données et conservation

- **PostgreSQL** : propriétaire, comptes, sessions, clés, tâches, réponses aux validations, compteurs. Détail dans le [schéma backend](05-SCHEMA-BACKEND.md).
- **Bucket** : fichiers, corrections et résultats, rangés par tâche. Aucune valeur issue des fichiers n'est copiée dans PostgreSQL. Accès uniquement par l'API.
- **Expiration à 7 jours** : l'accès est refusé dès l'échéance. La suppression réelle est faite par une purge quotidienne, lancée par GitHub Actions car le plan gratuit de Railway n'a pas de tâches planifiées. Elle appelle `POST /v1/maintenance/purge` avec `MAINTENANCE_TOKEN`, un secret connu seulement du serveur et de GitHub.
- **Local** : pas d'expiration ; les fichiers restent sur le PC.

## 11. Déploiement et exploitation

- **Tests automatiques** à chaque envoi de code ; déploiement seulement s'ils passent.
- **Sauvegarde** : copie quotidienne de la base, déclenchée par GitHub Actions et faite par l'API, chiffrée avant stockage dans l'espace privé de Railway, conservée 14 jours. GitHub n'a donc aucun accès à la base. Le serveur ne peut pas rouvrir les copies. Restauration testée avant la mise en ligne, puis chaque trimestre : [guide](SAUVEGARDE.md).
- **Surveillance** : contrôle du site, de `/health` et de la base deux fois par jour, pour ne pas réveiller le service en permanence. Une panne peut donc être signalée avec plusieurs heures de retard. Chaque contrôle est envoyé à l'API pour la page `/etat` ; un contrôle fait pendant une panne est gardé par GitHub et envoyé au suivant.
- **Alerte** : un contrôle ou une purge qui échoue envoie un e-mail de GitHub au propriétaire. Pour vérifier qu'il arrive : onglet Actions, « Surveillance », « Run workflow », cocher « Simuler une panne ».
- **Limite à connaître** : GitHub suspend les tâches planifiées d'un dépôt public après 60 jours sans activité. Il faut alors les réactiver dans l'onglet Actions. L'accès aux fichiers expirés reste refusé, mais ils ne sont plus effacés.
- **Erreurs** : journaux JSON avec identifiant de requête. L'utilisateur ne voit que cet identifiant.
- **Dépenses** : aucune carte bancaire enregistrée chez Railway, donc aucun dépassement facturable.

### Variables d'environnement

`APP_ENV`, `DATABASE_URL_API`, `DATABASE_URL_SYSTEM`, `DATABASE_URL_MIGRATION` (absente du serveur), `RELAY_SECRET`, `IP_HASH_SECRET`, `STORAGE_BACKEND`, `STORAGE_PATH`, `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `LLM_PROVIDER`, `LLM_MODEL`, `GROQ_API_KEY`, `OLLAMA_URL`, `WEB_ORIGIN`, `MAINTENANCE_TOKEN`, `BACKUP_PUBLIC_KEY`

Deux fichiers séparés, jamais versionnés : `.env` pour le PC, `.env.production` pour les commandes vers la base en ligne. Ils ne doivent pas viser la même base : deux serveurs se prendraient leurs tâches.

Côté interface : `NUXT_API_URL` et `NUXT_RELAY_SECRET`, utilisées uniquement par le serveur Nuxt, et `NUXT_PUBLIC_FILES_URL`, publique, pour la page `/essai`. Pour les écrans privés : `NUXT_ANALYSE_URL` et `NUXT_ANALYSE_SECRET` (égal à `RELAY_SECRET`), utilisées uniquement par le serveur, et `NUXT_PUBLIC_ANALYSE_URL`, l'adresse où le navigateur envoie et télécharge les fichiers. Pour les comptes : les variables de la section « Envoi des codes ».

**Relais** : `/api/v1/…` ne transmet qu'une liste fermée d'adresses, refuse toute écriture venue d'un autre site et n'envoie à l'API que le cookie `tamis_session`. Le secret reste sur le serveur. Il ne transmet pas les visites d'un appareil qui porte `tamis_proprietaire`, un cookie d'un an que l'API pose quand elle reconnaît le propriétaire. Ce cookie ne donne aucun droit.

## 12. Tests

| Niveau | Contenu |
|---|---|
| Moteur | Chaque règle de détection et de correction, reproductibilité, cas limites (fichier vide, une colonne, encodages) |
| Qualité | Erreurs injectées dans les jeux fictifs ; 90 % de détection minimum |
| API | Isolation entre deux clés, quotas, révocation, double envoi, fichiers piégés |
| IA | Réponse invalide, nombre inventé, panne, quota épuisé |
| Mémoire | Fichiers de 10 Mo dans un conteneur Docker limité à 0,5 Go |
| Interface | Parcours complet, mobile, clavier, démo avec l'API arrêtée |

## 13. Risques techniques

| Risque | Vérification prévue |
|---|---|
| Mémoire ou vitesse insuffisante sur Railway | Déployer un prototype du moteur dès le début du développement |
| Premier appel lent ou en erreur `502` au réveil | Nouvelle tentative automatique et message « Démarrage du serveur » ; à documenter pour les amis |
| Relais Nuxt vers l'API sur Vercel | Tester connexion et cookie dès le prototype |
| Quota Groq gratuit trop faible | Lire les limites dans le compte avant de coder ; textes standards sinon |
| Textes de `qwen2.5:3b` médiocres en français | Comparer avec `phi4-mini` sur les jeux de test |
| Cube trop lourd pour un téléphone | Mesurer sa taille et le temps de filtrage sur un appareil modeste |
| Animations saccadées sur un PC ou téléphone modeste | Mesurer la fluidité ; réduire le nombre de grains si besoin |

## 14. Évolutions prévues

- **V2 et V3** : la lecture d'une base et les prévisions sont faites (sections 6.8 et 9). Les identifiants d'une base ne sont pas gardés : une lecture planifiée devra d'abord les chiffrer.
- **V4** : les analyses planifiées devront être déclenchées depuis l'extérieur, comme la purge.
