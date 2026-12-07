# Détection d'anomalies dans un graphe Lichess

Projet de groupe — Sujet 3. Nous cherchons à comprendre **quand les relations entre joueurs aident à détecter des comportements inhabituels**, en complément de leurs statistiques individuelles.

Nous utilisons des parties d'échecs Lichess. Par exemple, deux joueurs qui s'affrontent très souvent avec des victoires presque toujours du même côté peuvent former une paire à étudier. Cela ne constitue pas, à lui seul, une preuve de triche.

## Ce qui a été fait

- Préparation de l'échantillon **G1** : 250 835 parties de blitz de septembre 2025, 55 381 joueurs et 225 833 paires de joueurs.
- Mise à disposition de quatre fichiers Parquet : parties, joueurs, paires et nombres de demi-coups. Les identifiants sont pseudonymisés.
- Définition du modèle Neo4j : un nœud `Player` par joueur, une relation `PLAYED` par partie et une relation `PAIR` pour regrouper les rencontres entre deux joueurs.
- Écriture des scripts d'export, d'import, de calcul des agrégats et de contrôle du graphe.

## État actuel et suite

Les données G1 et les scripts Neo4j sont présents sur `main`. Les scripts de préparation des données et une configuration Docker adaptée se trouvent sur `lichess-data-neo4j` : leur intégration reste à terminer pour rendre l'ensemble reproductible.

Les détecteurs, les expériences comparatives et leurs résultats restent à réaliser. Il faudra définir les anomalies recherchées, comparer des scores fondés sur les propriétés et sur les relations, puis faire varier les conditions d'expérience.

Les étapes sont expliquées simplement dans le [journal de bord](JOURNAL.md).

## Où trouver les informations

| Dossier | Contenu |
|---|---|
| [Données](data/processed/READEME.md) | Fichiers G1, contenu et limites |
| [Neo4j](neo4j/README.md) | Modèle et scripts disponibles |
| [Stratégies](strategies/README.md) | Détecteurs à développer |
| [Expériences](experiments/README.md) | Comparaisons à mettre en place |
| [Résultats](results/README.md) | Mesures et graphiques à produire |

Pour chaque expérience, nous conserverons les paramètres et la graine aléatoire afin de pouvoir la relancer.
