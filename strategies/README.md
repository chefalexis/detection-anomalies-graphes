# strategies/ — Stratégies de détection

**Une stratégie = un fichier.** Chaque stratégie attribue un **score d'anomalie** à chaque objet (plus le score est élevé, plus l'objet est suspect).

## Fichiers prévus

| Fichier | Information utilisée |
|---|---|
| `proprietes.py` | Uniquement les **propriétés** des objets (montants, dates, attributs…). |
| `structure.py` | Uniquement la **structure** du graphe (degré, voisinage, triangles, cycles, chemins…). |
| `combinee.py` | Les **deux** à la fois. |

## Interface commune

Pour que `experiments/` puisse comparer les stratégies, elles exposent toutes la même fonction :

```python
def score(driver, params: dict) -> pandas.DataFrame:
    """Retourne un DataFrame avec les colonnes : id, score."""
```

## À documenter dans chaque fichier

En tête de fichier, préciser :
- quelles informations sont utilisées ;
- comment elles sont combinées pour obtenir le score ;
- les paramètres et leurs valeurs par défaut.
