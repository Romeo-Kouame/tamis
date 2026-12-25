# Jeux de données

Uniquement des données **fictives**, avec des erreurs connues pour tester le moteur.

| Fichier | Domaine | Particularités |
|---|---|---|
| `ventes.csv` | Commerce | Point-virgule, virgule décimale, Windows-1252 |
| `consultations.xlsx` | Santé | Titre au-dessus du tableau, vraies dates Excel, données personnelles fictives |
| `notes.csv` | École | UTF-8 avec BOM, matricules à zéro initial |
| `recoltes.csv` | Agriculture | Tabulations, pourcentages, montants avec unité |
| `livraisons.csv` | Transport | Codes postaux, heures, textes sur plusieurs lignes |
| `demo.csv` | Commerce | Fichier de la démo en ligne, créé par `uv run scripts/demo.py` |

`attendus/` contient les types attendus et la liste des erreurs placées. Pour tout recréer : `uv run datasets/generer.py`.

Ne jamais déposer ici de vraies données. Les fichiers personnels vont dans `data/`, ignoré par Git.
