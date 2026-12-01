# data/ — Données

Ce dossier contient les **scripts** qui permettent d'obtenir les données. Il ne contient pas les données elles-mêmes.

## Ce qu'on met ici

- un script de **téléchargement** si les données viennent d'une source existante (Kaggle, dataset public…) ;
- un script de **génération** si les données sont synthétiques (avec une graine aléatoire fixée) ;
- un script de **préparation** (nettoyage, échantillonnage, conversion en CSV prêts pour Neo4j) ;
- une courte **analyse des données** : entités, attributs, relations, caractéristiques structurelles (degrés, densité, composantes…).

## Ce qu'on ne met pas

Les gros fichiers (`.csv`, `.parquet`, `.zip`…) sont dans `data/raw/` et `data/processed/`, qui sont **ignorés par Git**. Chacun les recrée en lançant les scripts.

## Arborescence prévue

```
data/
├── raw/            # données brutes téléchargées (non versionnées)
├── processed/      # CSV prêts pour l'import Neo4j (non versionnés)
├── download.py     # ou generate.py
└── prepare.py
```
