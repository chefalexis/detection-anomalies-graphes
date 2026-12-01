# results/ — Résultats

Ce dossier contient les sorties des expériences : **CSV** de mesures et **graphiques**.

## Nommage

```
results/
├── AAAA-MM-JJ_<experience>.csv
└── figures/
    └── <experience>_<mesure>.png
```

Exemple : `2026-12-08_taille-graphe.csv`, `figures/taille-graphe_rappel.png`.

## Colonnes attendues dans les CSV

`strategie, graine, taille, densite, proportion_anomalies, bruit, precision, rappel, auc, precision_at_k, temps_s`

On peut ajouter des colonnes au besoin. On n'en retire pas.

## Règle

Un résultat **n'est jamais modifié à la main** : il est toujours produit par un script de `experiments/`.
