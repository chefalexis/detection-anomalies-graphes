# neo4j/ — Base Neo4j du projet Lichess (L3)

La base de travail contient l'échantillon **G1** de septembre 2025 (store `g1`) : un nœud `Player` par
compte, une relation `PLAYED` par partie (avec ses demi-coups `plies`), et une relation `PAIR` par paire
de comptes, avec ses agrégats calculés en Cypher. Schéma et justification : [`MODELE.md`](MODELE.md).

**G1 seul (préenregistrement, écart PR-5).** Les expériences se font sur G1. Les stores `g2` et `g3`
sont **conservés**, seulement pour la reprise exploratoire du point central sur G2 prévue par PR-5. Ils
ont été importés le 5/12, **avant** l'ajout de `plies` : il faut les réimporter
(`python neo4j/import.py --store g2`) avant tout usage, sinon `checks.py` échoue (« aucune relation
PLAYED sans plies »).

## Pourquoi la configuration a changé

Le `docker-compose.yml` du squelette (`neo4j:5`, mot de passe `password` en clair, `data/processed/`
monté en entier) a été remplacé en L3 par une adaptation de celui du projet antérieur du groupe
(`projet_sujet3_P1-P3`, commit `748d83c`), qui avait fait ses preuves :

| Point | Squelette | Maintenant |
|---|---|---|
| Version | `neo4j:5` (non figée) | `neo4j:2026.10.1-community-trixie`, GDS 2026.10.1, APOC 2026.10.1 |
| Mot de passe | en clair dans le fichier | `NEO4J_PASSWORD` lu dans `.env` (jamais commité) |
| Mémoire | par défaut | tas 4 Go, cache de pages 3 Go, 2 Go au plus par transaction (`.env`) |
| Arrêt | 10 s, puis le conteneur est tué | `stop_grace_period: 2m` |
| Jeux de données | un seul volume | un volume par store, choisi par `NEO4J_STORE` : `g1` (travail, par défaut), `test` (tests) ; `g2` et `g3` conservés (PR-5) |
| Montage de données | `./data/processed` (tout, en écriture) | **seulement** `./data/neo4j_import`, en lecture seule |

Le dossier des plugins (`./neo4j/plugins`, jars APOC et GDS ignorés par Git) est aussi monté : c'est
du code, pas des données. Les jars ont été copiés depuis le projet antérieur (mêmes SHA-256) ; sinon,
`NEO4J_PLUGINS` les télécharge au premier démarrage.

**Isolement.** Les dossiers des étiquettes, des pseudonymes, de la vérité terrain et des tables de
travail ne sont jamais montés.
`tests/test_isolation.py` le vérifie sur `docker-compose.yml`, et `neo4j/checks.py` sur le conteneur en
marche. Aucun fichier de ce dossier ne lit les étiquettes ni la vérité terrain.

## Fichiers

| Fichier | Rôle |
|---|---|
| `export.py` | CSV pour `neo4j-admin` : `data/neo4j_import/<G>/players.csv` et `played.csv`, depuis `data/processed/<G>/games.parquet` |
| `import.py`, `import.ps1` | export, `neo4j-admin database import full` dans un conteneur éphémère, démarrage, contraintes, index, `PAIR`, contrôles |
| `01_constraints.cypher` | unicité de `Player.hid` |
| `02_indexes.cypher` | index sur `PLAYED.t` (requêtes par fenêtre de temps) |
| `03_pairs.cypher` | relations `PAIR` et leurs agrégats (définitions du préenregistrement, section 2), par lots de 1 000 comptes |
| `04_checks.cypher`, `checks.py` | effectifs égaux aux Parquet, `plies` sur toutes les `PLAYED`, schéma autorisé, aucune clé d'étiquette, montages, versions |
| `demarrage.py` | mesure du démarrage à chaud d'un store (3 cycles arrêt, démarrage, attente de GDS) |
| `05_detecteurs.cypher`, `parite_detecteurs.py` | L5 : S1₂, S1, S1a et S2 en Cypher (lecture seule) ; parité avec les scores Python (`data/scores/`) sur g1 et sur les 20 graines de C0 (store `test`) |
| `06_gds.cypher`, `gds.py` | L5 : S5 exploratoire, Leiden (pondéré par n) et nodeSimilarity (topK = 10) en mode stream sur g1 ; sorties dans `data/gds/g1/` (hors Git) |
| `commun.py` | `.env`, `docker compose`, driver, exécution des fichiers Cypher |
| `MODELE.md` | schéma du graphe et justification |

Ce dossier n'a **pas de `__init__.py`**, et ne doit pas en avoir : sinon il masquerait le paquet Python
`neo4j` (le driver). Les scripts se lancent donc comme fichiers.

## Utilisation

Prérequis : Docker Desktop démarré, `.env` avec `NEO4J_PASSWORD` (voir `.env.example`), données de L1 dans
`data/processed/`.

```powershell
powershell -ExecutionPolicy Bypass -File neo4j\import.ps1 -Store g1    # ou : python neo4j/import.py --store g1
python neo4j/checks.py --store g1                                       # contrôles seuls
$env:NEO4J_TESTS = "1"; python -m pytest -q -m neo4j                    # parité Python/Cypher sur G1
```

Changer de store à la main (une seule base active à la fois), entre `g1` (travail) et `test` :

```powershell
$env:NEO4J_STORE = "g1"; docker compose stop
$env:NEO4J_STORE = "test"; docker compose up -d
```

`docker compose` signale alors que les volumes des autres stores « ne correspondent pas » au fichier : ce
message est normal, les volumes sont laissés intacts.

Navigateur : http://localhost:7474 (utilisateur `neo4j`, mot de passe de `.env`).

## Durées et tailles mesurées

Source : `results/neo4j/import_<store>.json`. L'export CSV prend moins de 3 s par échantillon.

**g1, réimporté le 6/12 avec `plies` (L3b)** : `neo4j-admin` 15,9 s, démarrage 53,2 s, contraintes et index
1,5 s, `PAIR` 8,4 s ; base 120 Mo, journaux de transactions 269 Mo.

**Démarrage à chaud de g1** (`results/neo4j/demarrage_g1.json`, 3 cycles le 6/12) : 43,9 s, 47,4 s et
41,3 s, soit une médiane de **43,9 s** et un minimum de 41,3 s, contre 201,3 s au tout premier démarrage.
L'arrêt prend environ 11 s. Mémoire du conteneur après le démarrage : environ 4,47 Gio sur 11,54 Gio.

**Premier import, 5/12 (avant `plies`)** :

| Store | Player | PLAYED | PAIR | neo4j-admin | Démarrage | Contraintes et index | PAIR (Cypher) | Base | Journaux de transactions |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| g1 | 55 381 | 250 835 | 225 833 | 17,4 s | 201,3 s | 1,4 s | 8,6 s | 120 Mo | 269 Mo |
| g2 | 131 000 | 999 360 | 898 021 | 83,0 s | 156,0 s | 2,7 s | 31,2 s | 506 Mo | 814 Mo |
| g3 | 256 850 | 3 026 780 | 2 726 470 | 93,8 s | 122,5 s | 3,9 s | 86,7 s | 1 525 Mo | 1 911 Mo |

Le démarrage comprend l'attente de Bolt et du chargement de GDS. Les journaux de transactions viennent
surtout de la création des relations `PAIR`.

### Historique : g2 et g3, importés le 5/12, conservés le 6/12 (PR-5)

Les lignes g2 et g3 du tableau ci-dessus restent comme mesures. Ces stores n'ont pas `plies` : à
réimporter avant la reprise exploratoire prévue par PR-5, et pour rien d'autre sans nouvel écart déclaré.

## Repartir de zéro

Relancer `python neo4j/import.py --store <store>` : `neo4j-admin` écrase la base du store
(`--overwrite-destination=true`), et `03_pairs.cypher` supprime les `PAIR` existantes avant de les recréer.
