# Expériences

Ce dossier accueillera les scripts de comparaison des détecteurs. Il ne contient pas encore d'expérience exécutable.

## À faire avec les données G1

1. Définir les anomalies recherchées et les objets évalués : joueurs ou paires.
2. Utiliser des anomalies connues ou en introduire de manière contrôlée dans une copie des données. Garder leur liste séparée des informations accessibles aux détecteurs.
3. Appliquer toutes les méthodes aux mêmes données.
4. Mesurer les anomalies retrouvées, les fausses alertes, les anomalies manquées et le temps de calcul. Comparer aussi la précision parmi les premiers objets du classement (`précision@k`).
5. Répéter avec plusieurs tirages aléatoires : au moins cinq graines sont prévues pour obtenir une moyenne et un écart-type.
6. Faire varier progressivement la taille du graphe, le bruit ou l'intensité des anomalies, puis comparer les résultats.

Les anomalies introduites ne devront pas être une simple copie de la règle d'un détecteur. Prévoir aussi des cas normaux qui leur ressemblent.

Enregistrer les paramètres avec chaque mesure pour pouvoir relancer l'expérience et expliquer les écarts entre méthodes.

Voir le [journal](../JOURNAL.md) pour l'ordre des prochaines étapes.
