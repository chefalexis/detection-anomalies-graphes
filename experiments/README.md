# experiments/ — Protocole et mesures

Ce dossier contient tout ce qui sert à **comparer les stratégies**.

## Contenu prévu

| Fichier | Rôle |
|---|---|
| `PROTOCOLE.md` | Description du protocole : jeux testés, paramètres, nombre de répétitions. |
| `inject.py` | Injection d'**anomalies contrôlées** dans le graphe (si le jeu n'a pas d'anomalies connues). |
| `metrics.py` | Calcul des mesures : précision, rappel, faux positifs et faux négatifs, AUC, précision@k, temps d'exécution. |
| `run.py` | Lance toutes les stratégies sur une configuration et enregistre les résultats dans `results/`. |
| `vary_graph.py` | Fait varier la structure du graphe (taille, densité, degrés, communautés, proportion d'anomalies, bruit). |

## Règles

- **Répéter chaque mesure plusieurs fois** (au moins 5 graines différentes) et indiquer la moyenne et l'écart-type.
- **Enregistrer les paramètres** (graine, taille, densité…) avec chaque résultat.
- Une expérience doit pouvoir être relancée avec **une seule commande**.
