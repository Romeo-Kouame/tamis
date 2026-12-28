# Tamis

Tamis transforme un fichier de données brut en décisions justifiées : il diagnostique, propose un nettoyage, analyse, puis recommande en montrant ses preuves.

**Principe : le code calcule, l'IA explique.** Aucun chiffre affiché ne vient d'un modèle de langage.

**[Voir la démo en ligne](https://tamis-mocha.vercel.app/demo)** : une analyse complète sur des ventes fictives, sans compte.

![Écran des décisions : la première, « Savon parfumé », montre une marge négative, avec sa preuve, sous la zone où poser une question](docs/captures/decisions.png)

![Tableau de bord en thème sombre, filtré sur Bouaké : chaque chiffre et chaque courbe suit le filtre](docs/captures/tableau-de-bord.png)

![La même comparaison en barres, en évolution puis en nuage de points : l'écran de la démo se transforme sans se recharger](docs/captures/formes.webp)

> En ligne et testé de bout en bout : démo, API, espace privé, explications par IA et assistant. Les améliorations continuent.

| Essayer | Lien |
|---|---|
| Changer un prix et voir l'effet sur la marge | [Simulateur « Et si ? »](https://tamis-mocha.vercel.app/demo?vue=simulation) |
| Comprendre un chiffre, jusqu'à ses lignes | [Onglet « Comprendre »](https://tamis-mocha.vercel.app/demo?vue=comprendre) |
| Voir la suite probable, avec sa marge d'erreur | [Prévision](https://tamis-mocha.vercel.app/demo?vue=comprendre&c=prevision) |
| Voir les décisions en plein écran, une par une | [Mode présentation](https://tamis-mocha.vercel.app/demo?vue=decisions&diapo=1) |
| Envoyer un petit fichier sans compte | [Essai en direct](https://tamis-mocha.vercel.app/essai) |
| Comprendre comment le projet a été construit | [Étude de cas](https://tamis-mocha.vercel.app/etude-de-cas) |
| Lire le site en anglais | [English version](https://tamis-mocha.vercel.app/en) |
| Voir ce qui marche en ce moment | [État du service](https://tamis-mocha.vercel.app/etat) |

## Ce que le projet montre

- **Nettoyage réversible** : aucune correction risquée sans accord, original jamais modifié, journal complet.
- **Statistiques prudentes** : chaque écart est testé, corrigé pour les comparaisons multiples et vérifié par une seconde méthode. Sur 264 tableaux tirés au hasard, aucune décision n'a reçu une confiance élevée.
- **Prévisions qui avouent leur marge** : trois méthodes simples, essayées sur le passé caché du fichier. Trop peu de recul, et Tamis se tait.
- **Tableau de bord instantané** : les filtres se calculent dans le navigateur à partir de sommes préparées par DuckDB ; un test vérifie que les deux donnent les mêmes totaux.
- **Plusieurs sources** : fichiers mis bout à bout ou croisés, Google Sheets, base PostgreSQL en lecture seule dont les identifiants ne sont jamais gardés.
- **Isolation vérifiée** : chaque clé ne voit que ses analyses, grâce aux règles de PostgreSQL (RLS). Les tests tournent sur une vraie base, avec demandes simultanées et pannes provoquées.
- **Assistant fondé sur un RAG** : recherche par mots (BM25) et par sens (vecteurs) dans la documentation, puis réponse rédigée par une IA, affichée au fur et à mesure une fois ses sources vérifiées. Sur 32 questions jamais utilisées pour le régler, la bonne source est trouvée 29 fois. [Fonctionnement et mesures](docs/02-TRD.md#recherche-dans-la-documentation-rag)
- **Accessibilité** : utilisable au clavier, thèmes clair et sombre, mouvement réduit, chaque graphique disponible en tableau.

## Technologies

Python, DuckDB et Parquet pour le moteur ; FastAPI et PostgreSQL pour l'API ; Vue et Nuxt pour l'interface.

## Installation

Prérequis : [uv](https://docs.astral.sh/uv/), Node.js 24 et Docker.

```sh
uv sync
npm ci --prefix web
uv run scripts/installer.py   # base locale et .env
uv run scripts/check.py       # tous les tests
```

Pour analyser un fichier sur votre ordinateur, sans rien envoyer en ligne :

```
uv run tamis analyser datasets/ventes.csv --objectif "Augmenter les ventes" --valider
```

Le dossier créé contient les données propres, un rapport PDF, le journal des corrections et les résultats en JSON. Sans `--valider`, seules les corrections sans risque sont appliquées.

Pour recalculer les résultats de la démo : `uv run scripts/demo.py`.

Pour lancer l'interface, copiez les lignes `NUXT_…` de `.env` dans `web/.env`, puis `npm run dev --prefix web`. Pour l'API :

```sh
uv run --env-file .env tamis-admin proprietaire   # votre accès aux écrans privés
uv run --env-file .env tamis-admin cle "Moi"
uv run --env-file .env uvicorn --factory tamis_api.main:create_app
```

Pour rejouer tout le parcours dans un vrai navigateur, avec une base de test : `uv run scripts/parcours.py`.

## Documentation

| Document | Contenu |
|---|---|
| [PRD](docs/01-PRD.md) | Ce que fait le produit |
| [TRD](docs/02-TRD.md) | Choix techniques |
| [App Flow](docs/03-APP-FLOW.md) | Écrans et parcours |
| [UX/UI](docs/04-UX-UI.md) | Charte graphique |
| [Schéma backend](docs/05-SCHEMA-BACKEND.md) | Données et règles d'accès |
| [Plan](docs/06-PLAN-IMPLEMENTATION.md) | Étapes de construction |
| [Sauvegarde](docs/SAUVEGARDE.md) | Copie quotidienne et restauration |
| [Guide de l'API](docs/API.md) | Envoyer un fichier depuis un programme, avec exemples |

## Licence

[MIT](LICENSE)
