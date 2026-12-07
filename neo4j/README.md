# Neo4j — Graphe des parties Lichess

Les scripts de ce dossier permettent de représenter les données G1 dans Neo4j.

## Modèle retenu

- **`Player`** : un nœud par joueur.
- **`PLAYED`** : une relation par partie, des blancs vers les noirs, avec la date, le résultat, les Elo et le nombre de demi-coups.
- **`PAIR`** : une relation par paire de joueurs, qui résume leurs rencontres : nombre de parties, partage des points et fréquence sur 24 h, notamment.

Ce modèle conserve le détail des parties et facilite l'étude des relations entre adversaires. Le schéma détaillé figure dans [MODELE.md](MODELE.md).

## Ce qui est écrit

| Fichiers | Rôle |
|---|---|
| `export.py` | Transformer les données Parquet en CSV pour Neo4j |
| `import.py`, `import.ps1` | Enchaîner l'export, l'import et les contrôles |
| `01_constraints.cypher`, `02_indexes.cypher` | Assurer l'unicité des joueurs et indexer les dates |
| `03_pairs.cypher` | Calculer les relations `PAIR` et leurs agrégats |
| `04_checks.cypher`, `checks.py` | Contrôler les effectifs, les propriétés et la configuration |
| `commun.py` | Fonctions communes de connexion et d'exécution |

## À terminer

Sur `main`, la configuration Docker, les dépendances et les chemins de données ne sont pas encore alignés avec ces scripts. La branche `lichess-data-neo4j` contient une configuration adaptée et les dépendances complémentaires à intégrer.

La prochaine étape est de rendre l'import G1 reproductible, puis de vérifier les effectifs obtenus. Les agrégats `PAIR` prépareront les détecteurs ; ils ne constituent pas encore une comparaison de méthodes. Voir la suite dans le [journal](../JOURNAL.md).
