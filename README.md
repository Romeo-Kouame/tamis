# Tamis

Tamis transforme un fichier de données brut en décisions justifiées : il diagnostique, propose un nettoyage, analyse, puis recommande en montrant ses preuves.

**Principe : le code calcule, l'IA explique.** Aucun chiffre affiché ne vient d'un modèle de langage.

**[Voir la démo en ligne](https://tamis-mocha.vercel.app/demo)** : une analyse complète sur des ventes fictives, sans compte.

![Écran des décisions : la première, « Savon parfumé », montre une marge négative avec son graphique et son niveau de confiance](docs/captures/decisions.png)

![Tableau de bord en thème sombre, filtré sur une ville : chaque chiffre et chaque graphique suit le filtre](docs/captures/tableau-de-bord.png)

> Projet en cours de construction. Le moteur fonctionne en local et la démo est en ligne ; l'API et l'analyse de vos propres fichiers sur le site restent à construire. Avancement : [plan d'implémentation](docs/06-PLAN-IMPLEMENTATION.md).

## Ce que le projet montre

- **Nettoyage réversible** : aucune correction risquée sans accord, original jamais modifié, journal complet.
- **Statistiques prudentes** : chaque écart est testé, corrigé pour les comparaisons multiples et vérifié par une seconde méthode. Sur 264 tableaux tirés au hasard, aucune décision n'a reçu une confiance élevée.
- **Tableau de bord instantané** : les filtres se calculent dans le navigateur à partir de sommes préparées par DuckDB ; un test vérifie que les deux donnent les mêmes totaux.
- **Accessibilité** : utilisable au clavier, thèmes clair et sombre, mouvement réduit, chaque graphique disponible en tableau.

## Technologies

Python, DuckDB et Parquet pour le moteur ; FastAPI et PostgreSQL pour l'API ; Vue et Nuxt pour l'interface.

## Installation

Prérequis : [uv](https://docs.astral.sh/uv/), Node.js 24 et Docker.

```sh
uv sync
npm ci --prefix web
uv run scripts/check.py
```

Pour analyser un fichier sur votre ordinateur, sans rien envoyer en ligne :

```
uv run tamis analyser datasets/ventes.csv --objectif "Augmenter les ventes" --valider
```

Le dossier créé contient les données propres, un rapport PDF, le journal des corrections et les résultats en JSON. Sans `--valider`, seules les corrections sans risque sont appliquées.

Pour recalculer les résultats de la démo : `uv run scripts/demo.py`.

Pour lancer l'interface : `npm run dev --prefix web`. Pour l'API : `uv run uvicorn tamis_api.main:app --reload`.

La base locale demande un fichier `.env`, créé à partir de `.env.example`, puis `docker compose up -d`.

## Documentation

| Document | Contenu |
|---|---|
| [PRD](docs/01-PRD.md) | Ce que fait le produit |
| [TRD](docs/02-TRD.md) | Choix techniques |
| [App Flow](docs/03-APP-FLOW.md) | Écrans et parcours |
| [UX/UI](docs/04-UX-UI.md) | Charte graphique |
| [Schéma backend](docs/05-SCHEMA-BACKEND.md) | Données et règles d'accès |
| [Plan](docs/06-PLAN-IMPLEMENTATION.md) | Étapes de construction |

## Licence

[MIT](LICENSE)
