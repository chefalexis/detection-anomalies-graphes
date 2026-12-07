# Données G1 — Parties de blitz Lichess

G1 contient **250 835 parties de septembre 2025**, entre **55 381 joueurs**, regroupées en **225 833 paires de joueurs**.

Les données proviennent de la [base ouverte Lichess](https://database.lichess.org/), sous licence CC0, via son miroir Hugging Face. Elles ont été filtrées, échantillonnées par joueurs et pseudonymisées : les noms sont remplacés par des identifiants.

## Fichiers disponibles

| Fichier | Une ligne représente | Informations principales |
|---|---|---|
| `games.parquet` | Une partie | Joueurs, date, résultat, Elo, cadence et type de fin |
| `players.parquet` | Un joueur | Nombre de parties, résultats, Elo et adversaires |
| `pairs.parquet` | Deux joueurs qui se sont affrontés | Nombre de rencontres, répartition des points et activité sur 24 h |
| `plies.parquet` | Une partie | Nombre de demi-coups, c'est-à-dire de coups joués par un seul camp |

`gid` identifie une partie ; `hid` identifie un joueur. Les colonnes `w` et `b` de `games` désignent les joueurs blancs et noirs ; `u` et `v` désignent ceux d'une paire. Le fichier `plies` se relie à `games` par `gid`.

## Utilisation prévue

Ces fichiers servent à construire le graphe Neo4j, calculer des scores d'anomalie et comparer les méthodes. Les étapes sont décrites dans le [journal](../../JOURNAL.md).

Sur `main`, les quatre fichiers sont dans ce dossier. Les scripts Neo4j attendent actuellement `data/processed/G1/` : les chemins doivent être harmonisés avant l'import. Les scripts de préparation se trouvent sur la branche `lichess-data-neo4j`.

## Limites à retenir

- Les données couvrent un seul mois et uniquement le blitz.
- Seules les rencontres entre joueurs sélectionnés sont conservées : leur activité complète n'est pas visible et la concentration sur certains adversaires peut être surestimée.
- Une paire inhabituelle ne prouve pas une triche. Il reste à définir les anomalies et les cas de référence pour l'évaluation.
- Les identifiants sont pseudonymisés, pas anonymes. Ne pas mélanger des fichiers produits avec des secrets de pseudonymisation différents.
