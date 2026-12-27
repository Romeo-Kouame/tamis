# Guide de l'API

Envoyez un fichier CSV ou Excel et une question. Tamis nettoie les données, les analyse, puis recommande en montrant ses preuves.

- **Adresse** : `https://tamis-api-production.up.railway.app`
- **Essai dans le navigateur** : [`/docs`](https://tamis-api-production.up.railway.app/docs). Cliquez sur « Authorize » et collez votre clé.
- **Votre clé** commence par `tamis_`. Gardez-la dans une variable d'environnement, jamais dans votre code. Si elle fuit, demandez sa révocation.

## En une minute, avec Python

Le script [`exemple_api.py`](../web/public/exemple_api.py) fait tout : envoi, suivi, résultat et rapport PDF. Il ne demande aucune installation.

```sh
export TAMIS_CLE="tamis_…"
python exemple_api.py ventes.csv "Quels produits dois-je arrêter ?"
```

Sous Windows (PowerShell), remplacez la première ligne par `$env:TAMIS_CLE = "tamis_…"`.

## Les étapes, avec curl

**1. Envoyer le fichier**

```sh
curl https://tamis-api-production.up.railway.app/v1/jobs \
  -H "Authorization: Bearer $TAMIS_CLE" \
  -H "Idempotency-Key: ventes-janvier" \
  -F file=@ventes.csv \
  -F objective="Quels produits dois-je arrêter ?" \
  -F mode=auto
```

| Champ | Rôle |
|---|---|
| `file` | Obligatoire. CSV, `.xlsx`, `.ods` ou `.json`, 10 Mo au maximum |
| `objective` | Ce que vous cherchez à savoir, 500 caractères au maximum |
| `mode` | `review` (par défaut) : vous validez les corrections. `auto` : seules les corrections sans risque sont appliquées. |
| `sheet` | Feuille du classeur à lire. Sans elle, `auto` prend la première feuille remplie et `review` vous demande. |
| `ai` | `true` (par défaut) : une IA peut rédiger les explications. `false` : textes standards. Voir « Ce que l'IA reçoit ». |

La réponse contient un `id`.

**2. Suivre l'analyse**, toutes les 2 à 5 secondes

```sh
curl https://tamis-api-production.up.railway.app/v1/jobs/ID -H "Authorization: Bearer $TAMIS_CLE"
```

| `status` | Sens |
|---|---|
| `queued` | En attente ; `position` donne la place dans la file |
| `running` | En cours ; `step` donne l'étape |
| `awaiting_review` | Votre réponse est attendue ; `waiting_for` dit laquelle |
| `completed` | Terminée |
| `failed` | Échec ; `error` donne la cause |
| `expired` | Fichiers inaccessibles, 7 jours après l'envoi |

**3. Lire le résultat**

| Adresse | Contenu |
|---|---|
| `GET /v1/jobs/ID/result` | Décisions, preuves, niveau de confiance, qualité avant et après |
| `GET /v1/jobs/ID/dashboard` | Sommes et effectifs par période et par catégorie, à filtrer vous-même |
| `POST /v1/jobs/ID/query` | Les mêmes chiffres, filtrés par le serveur |
| `GET /v1/jobs/ID/files/csv` | Données propres pour Excel. Aussi : `parquet`, `pdf`, `pptx` pour PowerPoint, `journal` |

Dans `result`, chaque élément de `decisions` contient :

| Champ | Contenu |
|---|---|
| `title` | Le constat |
| `evidence` | Les chiffres qui le prouvent |
| `explanation` | Ce que le constat veut dire, rédigé par l'IA. `null` sans IA. |
| `action` | Ce que vous pouvez faire |
| `confidence` | `high`, `medium` ou `low` (une piste, pas une décision) |
| `reasons` | Pourquoi ce niveau |

Si aucune conclusion n'est fiable, `message` l'explique et `decisions` est vide ou ne contient que des pistes.

`result` contient aussi de quoi dessiner vos propres graphiques :

| Champ | Contenu |
|---|---|
| `cleaning.flow` | Lignes reçues, retirées et gardées |
| `cleaning.map` | Problèmes par colonne et par tranche du fichier, avant et après nettoyage |
| `dashboard.matrix` | Lien entre chaque paire de mesures |
| `dashboard.sample` | 400 lignes au plus, tirées au hasard, sans identifiant, texte libre ni donnée personnelle détectée |

`answer` répond à votre objectif en deux ou trois phrases, si l'IA a pu le faire. `texts` vaut `ai` ou `standard`.

### Ce que l'IA reçoit

Votre objectif, le nom des colonnes non sensibles et les constats, sans aucun chiffre ni nom de catégorie. Vos lignes de données ne partent jamais. En ligne, le service est Groq. S'il ne répond pas ou si son quota gratuit du jour est épuisé, les textes sont standards. Les chiffres sont les mêmes avec ou sans IA.

N'écrivez pas de donnée personnelle dans `objective`. Pour ne rien envoyer du tout, utilisez `ai=false`.

## Valider les corrections

En mode `review`, l'analyse s'arrête à chaque question. Répondez avec `POST /v1/jobs/ID/decisions`, puis reprenez le suivi.

**`waiting_for: "sheet"`** : le classeur a plusieurs feuilles. Leurs noms sont dans `GET /v1/jobs/ID/preview`.

```json
{"kind": "sheet", "sheet": "Ventes 2025"}
```

**`waiting_for: "types"`** : vérifiez les types détectés dans `preview`. Ne citez que ce que vous changez.

```json
{"kind": "types", "columns": {"Code postal": "identifier"}, "sensitive": ["Téléphone"]}
```

Types possibles : `number`, `date`, `boolean`, `category`, `identifier`, `text`. Une colonne `sensitive` n'est ni analysée ni affichée. Si vous envoyez cette liste, elle remplace la détection automatique. Si tout est juste, envoyez `{"kind": "types"}`.

**`waiting_for: "corrections"`** : lisez `GET /v1/jobs/ID/corrections`. Répondez à chaque correction dont `safe` vaut `false`. Les autres sont appliquées d'office.

```json
{"kind": "corrections", "corrections": {
  "duplicates": {"accept": true},
  "fill-4": {"accept": true, "method": "median"},
  "outliers-6": {"accept": false}
}}
```

Les `method` possibles sont dans `options`. Sans `method`, la première est utilisée.

**Le même fichier chaque mois** : ajoutez `"remember": true` à ces deux réponses. Au fichier suivant qui a presque les mêmes colonnes, `GET /v1/jobs/ID/recipe` rend vos réponses, prêtes à renvoyer : `columns` et `sensitive` pour les types, `corrections` pour les corrections. Relisez-les : une correction nouvelle n'y figure pas et attend votre réponse. `null` veut dire qu'aucun fichier ne ressemble. Pour tout oublier : `DELETE /v1/recipes/ID`.

## Aller plus loin avec un résultat

**Poser une question**, en français :

```bash
curl -X POST "$URL/v1/jobs/ID/questions" -H "Authorization: Bearer $TAMIS_API_KEY" \
  -H "Content-Type: application/json" -d '{"question": "Quel produit a la plus faible marge ?"}'
```

`answer` contient la réponse, calculée par le code. `basis` dit sur quelles lignes et quelle période, `items` donne le classement. Si `status` vaut `unknown`, `answer` explique pourquoi et `suggestions` propose des questions. Si `ai` vaut `true`, une IA a choisi la mesure à calculer : vérifiez que c'est la bonne. Elle a reçu votre question, où les noms de catégories reconnus sont masqués, et le nom des colonnes, sans aucun chiffre. Une analyse envoyée avec `ai=false` ne l'utilise jamais.

**Comparer** à une analyse plus ancienne, avec les mêmes colonnes :

```json
POST /v1/jobs/ID/compare
{"before": "ID de l'analyse de référence"}
```

`measures` donne chaque mesure avant et après, `dimensions` détaille par catégorie, `warnings` signale ce qui fausse la comparaison, par exemple deux durées différentes.

**Partager en lecture seule** : `POST /v1/jobs/ID/share` avec `{"days": 1}`, `3` ou `7` renvoie un lien, montré une seule fois. La personne qui l'ouvre voit les décisions et le tableau de bord, sans pouvoir télécharger les données. `DELETE` sur la même adresse coupe le lien.

**Voir les lignes derrière un chiffre**, pour le vérifier :

```json
POST /v1/jobs/ID/rows
{"measure": "m3", "filters": {"d1": ["Bouaké"]}, "start": "2025-03-01", "end": "2025-03-01", "order": "high"}
```

`value` est la mesure recalculée sur les lignes trouvées, `total` leur nombre, `filled` celles où la mesure n'est pas vide, `rows` les lignes : d'abord le numéro dans votre fichier, puis une case par colonne de `columns`. `start` et `end` sont des périodes du cube ; `from_day`, `to_day`, `weekday` (0 pour lundi) et `hour` visent des jours ou des heures. `offset` et `limit` (200 au plus) donnent la suite. `hidden` nomme les colonnes personnelles, jamais renvoyées. Une analyse d'avant le 27 décembre 2026 répond `409` avec le code `no_rows`.

## Suivre une décision

Tamis peut refaire la même mesure dans un fichier plus récent. Une décision se suit si son champ `follow` vaut `1` (hausse espérée) ou `-1` (baisse) :

```json
POST /v1/followups
{"job_id": "ID", "decision": "ID de la décision", "note": "Prix relevé de 500 FCFA", "since": "2026-01-01"}
```

Le mois suivant, analysez le nouveau fichier, puis appelez `POST /v1/jobs/ID/followups` avec sa nouvelle analyse. La dernière mesure de `checks` donne l'état : `better`, `worse`, `stable`, `few` (moins de 30 lignes), `gone` (groupe absent) ou `early` (aucune ligne d'après la décision). `shared` vaut `true` si le reste du fichier a bougé autant : la décision n'y est alors sans doute pour rien. `GET /v1/followups` liste vos suivis ; `DELETE /v1/followups/ID` en efface un. Tamis garde votre note, le nom du groupe et ses moyennes, un an après la dernière mesure.

## Limites

| Limite | Valeur |
|---|---|
| Analyses | 20 par jour et par clé. Le compteur repart à minuit UTC. Supprimer une analyse ne rend pas de crédit ; un fichier refusé à l'envoi ne compte pas. |
| Requêtes | 60 par minute |
| Fichiers envoyés | Un à la fois, 60 par heure, même refusés |
| File d'attente | 5 analyses, tous clients confondus, dont 3 pour vous |
| Durée d'une analyse | 4 minutes |
| Taille d'un fichier | 10 Mo, 200 colonnes, 3 millions de cellules |
| Conservation | 7 jours. `DELETE /v1/jobs/ID` efface tout immédiatement. |

`GET /v1/me` donne votre consommation du jour.

## Erreurs

Toutes les erreurs ont la même forme :

```json
{"error": {"code": "quota_reached", "message": "Vous avez utilisé…", "request_id": "9f2c…"}}
```

| Code HTTP | Que faire |
|---|---|
| `401` | Vérifiez la clé |
| `404` | Vérifiez l'identifiant : il est faux, ou l'analyse appartient à une autre clé |
| `409` | Relisez l'état de l'analyse |
| `410` | Renvoyez le fichier : il a expiré |
| `413`, `415` | Fichier trop lourd, ou format non accepté |
| `422` | Corrigez ce que cite `fields` |
| `429` | Attendez la durée, en secondes, de l'en-tête `Retry-After` |
| `502`, `503` | Le serveur se réveille : réessayez après 5 secondes |

**Réveil** : le serveur s'endort quand personne ne l'utilise. Le premier appel peut prendre quelques secondes.

**Coupure pendant l'envoi** : renvoyez la même demande avec la même `Idempotency-Key`. Si la première était arrivée, vous recevez l'analyse existante au lieu d'en créer une seconde.

## Lire une feuille Google Sheets

`POST /v1/sheets` avec `{"url": "https://docs.google.com/spreadsheets/d/…"}` rend la feuille en CSV, à envoyer ensuite avec `POST /v1/jobs`. La feuille doit être ouverte à « Tous les utilisateurs disposant du lien ». Sinon : `422`, code `sheet_private`. 30 lectures par heure.

En cas de problème, transmettez le `request_id`, jamais votre clé ni votre fichier.
