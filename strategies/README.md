# Stratégies de détection

Ce dossier accueillera les méthodes qui classent les joueurs ou les paires de joueurs du plus au moins suspect. Aucun détecteur n'y est encore implémenté.

## À faire

Choisir d'abord ce que l'on évalue : un joueur ou une paire. Toutes les méthodes devront classer les mêmes objets.

Comparer au moins deux approches :

- **Propriétés** : utiliser les Elo, les résultats ou la longueur des parties.
- **Structure** : utiliser les adversaires, les rencontres répétées et le voisinage dans le graphe.
- **Combinaison**, si utile : réunir les deux types d'informations.

Chaque méthode devra produire un identifiant et un score, avec une explication simple de son calcul. Plus le score sera élevé, plus l'objet sera considéré comme suspect.

Le nombre d'adversaires reste une information structurelle, même s'il est stocké dans un tableau. Les étiquettes indiquant les anomalies serviront uniquement à l'évaluation, pas au calcul des scores.

La suite du projet est décrite dans le [journal](../JOURNAL.md).
