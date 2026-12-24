# Tamis

Tamis transforme un fichier de données brut en décisions justifiées : il diagnostique, propose un nettoyage, analyse, puis recommande en montrant ses preuves.

**Principe : le code calcule, l'IA explique.** Aucun chiffre affiché ne vient d'un modèle de langage.

> Projet en cours de construction. Les fondations sont posées ; le moteur n'est pas encore écrit. Avancement : [plan d'implémentation](docs/06-PLAN-IMPLEMENTATION.md).

## Technologies

Python, DuckDB et Parquet pour le moteur ; FastAPI et PostgreSQL pour l'API ; Vue et Nuxt pour l'interface.

## Installation

Prérequis : [uv](https://docs.astral.sh/uv/), Node.js 24 et Docker.

```sh
uv sync
npm ci --prefix web
uv run scripts/check.py
```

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
