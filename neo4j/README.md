# neo4j/ — Property Graph

Ce dossier contient les scripts Cypher qui construisent la base Neo4j à partir des CSV de `data/processed/`.

## Fichiers prévus

| Fichier | Rôle |
|---|---|
| `01_constraints.cypher` | Contraintes d'unicité sur les identifiants. |
| `02_indexes.cypher` | Index utiles aux requêtes de détection. |
| `03_import.cypher` | Import des nœuds puis des relations (`LOAD CSV`). |
| `04_checks.cypher` | Requêtes de vérification : nombre de nœuds et de relations, degrés… |
| `MODELE.md` | Schéma du graphe et justification des choix de modélisation. |

Les fichiers sont numérotés pour être exécutés **dans l'ordre**.

## Lancer Neo4j

À la racine du dépôt :

```bash
docker compose up -d
```

Le dossier `data/processed/` est monté dans le dossier `import/` de Neo4j : les CSV sont accessibles avec `LOAD CSV FROM 'file:///mon_fichier.csv'`.

## Repartir de zéro

```cypher
MATCH (n) DETACH DELETE n;
```

Ensuite, relancer les scripts dans l'ordre.
