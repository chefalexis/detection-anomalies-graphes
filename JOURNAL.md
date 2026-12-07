# Journal de bord

Ce journal résume l'avancement du projet et les prochaines étapes. Les nouvelles entrées sont ajoutées en haut.

## 2026-12-07 — Point d'avancement

### Ce qui a été fait

- Choix des parties de blitz Lichess de septembre 2025 et préparation de l'échantillon G1.
- Ajout des données : **250 835 parties, 55 381 joueurs et 225 833 paires**, avec les nombres de demi-coups dans un fichier séparé.
- Vérification des quatre fichiers : empreintes conformes à celles documentées et correspondance complète entre les parties et leurs nombres de demi-coups.
- Définition du graphe `Player` / `PLAYED` / `PAIR` et écriture des scripts Neo4j d'import, d'agrégation et de contrôle.
- Mise à jour des README pour présenter l'état réel du dépôt.

### Ce qui reste à terminer

Le travail est réparti entre `main` et `lichess-data-neo4j`. Il faut réunir les fichiers utiles, aligner la configuration Docker, les dépendances et les chemins des données, puis compléter les fichiers manquants nécessaires à la reproduction.

Les stratégies de détection et les résultats comparatifs ne sont pas encore présents dans le dépôt. Les vérifications des fichiers ne valident pas encore l'exécution complète de Neo4j.

### Suite du travail avec ces données

1. **Reconstruire le graphe G1.** Finaliser l'intégration, importer les données dans Neo4j et vérifier que les nombres de joueurs, de parties et de paires correspondent aux fichiers.
2. **Définir ce que l'on cherche.** Choisir si l'on classe des joueurs ou des paires et préciser ce qui sera considéré comme anormal. Exemple à étudier : des rencontres très répétées avec un déséquilibre de résultats inhabituel compte tenu des Elo.
3. **Créer au moins deux scores.** Le premier utilisera les statistiques individuelles ; le second les relations avec les adversaires. Une troisième méthode pourra combiner les deux. Toutes devront classer les mêmes objets.
4. **Préparer des cas connus pour l'évaluation.** En l'absence d'anomalies confirmées, en introduire dans une copie des données. Garder la liste de ces cas séparée des détecteurs et éviter de définir les anomalies uniquement par le score évalué.
5. **Comparer les méthodes.** Mesurer les anomalies retrouvées, les fausses alertes, les anomalies manquées, la qualité du classement et le temps de calcul. Répéter avec au moins cinq graines aléatoires, puis faire varier la taille du graphe et le bruit ou l'intensité des anomalies.
6. **Expliquer les résultats.** Produire quelques tableaux et graphiques, puis préciser dans quelles situations les relations entre joueurs aident et dans quelles situations elles n'apportent pas d'amélioration.

**Limite à garder en tête :** G1 ne conserve que les rencontres entre les joueurs sélectionnés. Les nombres d'adversaires et les concentrations observés ne décrivent donc pas toute leur activité sur Lichess.

## 2026-12-01 — Création du dépôt

Création de l'arborescence du projet : `data/`, `neo4j/`, `strategies/`, `experiments/` et `results/`.
