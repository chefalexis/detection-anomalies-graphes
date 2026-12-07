# Modèle du graphe (L3)

Définitions de référence : `docs/preregistration.md`, section 2.

## Schéma

```
(:Player {hid, n_games, elo_med})
    -[:PLAYED {gid, t, res, w_elo, b_elo, w_rd, b_rd, rd_absent, base, inc, term, tourn, plies}]->
(:Player)

(:Player)-[:PAIR {n, s_u, a, d_u, burst24, E, z}]->(:Player)        avec u.hid < v.hid
```

| Élément | Propriété | Type | Contenu |
|---|---|---|---|
| `Player` | `hid` | chaîne | HMAC-SHA256(SALT, pseudonyme en minuscules), 16 caractères ; contrainte d'unicité |
| | `n_games` | entier | parties du compte dans l'échantillon (n_u du préenregistrement) |
| | `elo_med` | entier | partie entière de l'Elo médian du compte dans l'échantillon |
| `PLAYED` (blancs → noirs) | `gid` | chaîne | HMAC-SHA256(SALT, URL de la partie), 16 caractères |
| | `t` | datetime | début de la partie (UTC) ; index `played_t` |
| | `res` | flottant | points des blancs : 1 ; 0,5 ; 0 |
| | `w_elo`, `b_elo` | entier | Elo avant la partie |
| | `w_rd`, `b_rd` | entier | variation d'Elo ; NULL dans les données → 0 |
| | `rd_absent` | booléen | vrai si `w_rd` ou `b_rd` était NULL (préenregistrement, section 1, écart L1-E1) |
| | `base`, `inc` | entier | cadence (secondes) |
| | `term` | chaîne | `Termination` |
| | `tourn` | booléen | partie de tournoi (arène ou système suisse) |
| | `plies` | entier | demi-coups (passe `movetext`, `data/processed/<G>/plies.parquet`) ; présent sur toutes les `PLAYED` (`checks.py`) |
| `PAIR` (u → v, u.hid < v.hid) | `n` | entier | parties de la paire |
| | `s_u` | flottant | part des points de u |
| | `a` | flottant | \|2 s_u − 1\| |
| | `d_u` | entier | somme des `rd` de u contre v (`rd` NULL compté comme 0) |
| | `burst24` | entier | maximum de parties de la paire dans une fenêtre [t ; t + 24 h], bornes incluses |
| | `E` | flottant | moyenne du score attendu de u, `1 / (1 + 10^((Elo_v − Elo_u)/400))`, Elo du moment |
| | `z` | flottant | `(s_u − E) / sqrt(max(E(1 − E), 10⁻⁴) / n)` |

## Justification

- **Multigraphe orienté par la couleur.** Une partie est un événement daté entre deux comptes ; la
  couleur porte l'Elo et la variation d'Elo de chaque camp. Une relation par partie garde tout le
  détail dont l'injecteur (L4) et les détecteurs (L5) ont besoin : chronologie, cadence, type de fin.
- **`PAIR` matérialisée.** Les détecteurs de structure travaillent sur le graphe des paires (S1, S2, S3,
  S4 du préenregistrement). Calculer les agrégats une fois, en Cypher, permet de les interroger
  directement, de mesurer leur coût, et de vérifier la **parité** avec Python. Sur G1, `n`, `s_u`, `a`,
  `d_u` et `burst24` sont exactement égaux à `pairs.parquet`, les 731 `d_u` NULL de `pairs.parquet` étant
  comptés comme 0 ; `z`, S1 et S1₂ sont égaux à 10⁻¹⁴ près (`tests/test_neo4j_parity.py`).
- **Une seule relation par paire, orientée u → v avec u.hid < v.hid.** La paire est non orientée ; l'ordre
  des `hid` fixe le côté de lecture des valeurs (`s_u`, `d_u`, `z`), comme dans `pairs.parquet`. Vu du
  côté de v : `s_v = 1 − s_u`, `z_vu = −z_uv`.
- **`rd` NULL → 0, avec `rd_absent`.** Décision du concepteur sur l'écart E1 : les parties restent, la
  somme des `rd` les compte pour 0 et l'indicateur les signale. Dans `pairs.parquet`, une paire dont tous
  les `rd` sont NULL a `d_u` NULL (731 paires dans G1) ; dans Neo4j, elle a `d_u = 0`.
- **`neo4j-admin database import full`** plutôt que `LOAD CSV` : import hors ligne, rapide (17 s pour G1),
  et un volume par store, sur le modèle du projet antérieur.
- **`elo_med`** sert à la tranche d'Elo de 200 points de l'injecteur (préenregistrement, section 4.1) :
  `floor(elo_med / 200)` est égal à `floor(Elo médian / 200)`.

## Ce qui n'est pas dans le graphe

- **Aucune étiquette** (classes de L2) et **aucune vérité terrain** (injections de L4) : `checks.py`
  vérifie que les clés de la base appartiennent au schéma ci-dessus et qu'aucune clé interdite
  n'existe.
- **Aucun pseudonyme ni URL** : seulement `hid` et `gid`.
- **S1 et S1₂ ne sont pas stockés** : ce sont des scores de détecteurs (L5), calculés à la demande à partir
  des relations `PAIR` (voir la requête de `tests/test_neo4j_parity.py`).
