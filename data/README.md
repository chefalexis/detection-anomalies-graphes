# data/ — Données

Ce dossier contient les **scripts** qui permettent d'obtenir les données. Il ne contient pas les données elles-mêmes.

## Ce qu'on met ici

- un script de **téléchargement** si les données viennent d'une source existante (Kaggle, dataset public…) ;
- un script de **génération** si les données sont synthétiques (avec une graine aléatoire fixée) ;
- un script de **préparation** (nettoyage, échantillonnage, conversion en CSV prêts pour Neo4j) ;
- une courte **analyse des données** : entités, attributs, relations, caractéristiques structurelles (degrés, densité, composantes…).

## Ce qu'on ne met pas

Les gros fichiers (`.csv`, `.parquet`, `.zip`…) sont dans `data/raw/` et `data/processed/`, qui sont **ignorés par Git**. Chacun les recrée en lançant les scripts.
Les pseudonymes en clair sont uniquement dans `data/private/`, qui est ignoré par Git et non monté dans Docker.

---

## Récupérer les données Lichess

Cette section s'adresse aux membres du groupe. Elle explique comment régénérer chez soi **exactement
les mêmes données** qu'à l'étape L1. Les données ne sont pas sur GitHub, parce que le dépôt est public.
Chacun les recrée avec le code de la branche `lichess`.

### Prérequis

- **Python 3.13** : `py -3.13` sous Windows, `python3.13` sous macOS ou Linux.
- **Chemin court sous Windows**, par exemple `C:\sujet3\` : au-delà de 260 caractères, `pip` échoue.
- **Disque.**
  - Les sorties occupent 3,8 Go, mesurés en L1 :

    | Sortie | Taille |
    |---|---:|
    | chunks | 1,18 Go |
    | tables du mois | 2,0 Go |
    | G1 + G2 + G3 | 0,22 Go |
    | `data/private/` | 0,38 Go |

  - Pendant `data.build`, DuckDB écrit aussi des fichiers temporaires dans `data/processed/_duckdb_tmp/`.
    Leur taille n'a pas été mesurée : gardez de la marge.
- **Réseau** : environ 7 Go reçus depuis Hugging Face (7,03 Go mesurés en L1).
- **Mémoire** : `data.build` utilise jusqu'à 8 Go de RAM. Sur une machine à 8 Go, passez à 4 Go (voir
  l'étape 5).

### Étapes

1. **Récupérez le sel (`SALT`) auprès de Marwane, en privé** : par message privé, ou de la main à la
   main. Jamais par GitHub (fichier, issue, pull request) ni sur un canal partagé. Avec le même sel, les
   identifiants `hid` et `gid` sont les mêmes chez les quatre membres, et les fichiers sont
   interchangeables.
2. **Clonez le dépôt et passez sur la branche `lichess`** :

   ```powershell
   git clone https://github.com/chefalexis/detection-anomalies-graphes.git C:\sujet3\detection-anomalies-graphes
   cd C:\sujet3\detection-anomalies-graphes
   git switch lichess
   ```

3. **Créez `.env` et collez-y le sel**, juste après `SALT=`, sans espace ni guillemets :
   - Windows : `copy .env.example .env`, puis ouvrez `.env` ;
   - macOS ou Linux : `cp .env.example .env`.
4. **Créez le venv et installez les paquets** :

   ```powershell
   # Windows
   py -3.13 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

   ```bash
   # macOS / Linux
   python3.13 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```

5. **Lancez la reproduction** :

   ```powershell
   # Windows
   powershell -ExecutionPolicy Bypass -File scripts\get_data.ps1
   # avec 8 Go de RAM : ajoutez -Memoire 4GB
   ```

   ```bash
   # macOS / Linux
   ./scripts/get_data.sh
   # avec 8 Go de RAM : MEMOIRE=4GB ./scripts/get_data.sh
   ```

   Le script enchaîne cinq étapes :
   1. contrôle de `.env`, sans afficher le sel ;
   2. extraction ;
   3. tables et échantillons ;
   4. indicateurs ;
   5. vérification.

   Le mois et les cibles sont lus dans `data/config.py`. **La dernière ligne doit être `OK`.**

### Durées et volumes mesurés en L1

| Étape | Durée |
|---|---|
| Extraction de 2025-09 (62 fichiers, au plus 4 requêtes simultanées) | 2 h 26 (de 81 à 229 s par fichier) |
| Tables, G1, G2, G3, indicateurs (`data.build`) | 16 à 19 min |
| Vérification (`data.verify`) | moins d'une minute |

Ces durées ont été mesurées sur un PC Windows 11 (12 cœurs logiques, 23,7 Go de RAM). La durée de
l'extraction dépend surtout du réseau.

**En cas d'interruption** (coupure réseau, fermeture du terminal, veille) : relancez **la même
commande**.
- Les fichiers déjà extraits sont sautés, et l'extraction reprend au fichier suivant.
- Un fichier interrompu est refait en entier, puisque son chunk n'est écrit qu'à la fin.
- Les erreurs réseau passagères (429, 5xx) sont réessayées automatiquement, avec un délai croissant.
- `data.build` refait toujours toutes ses sorties.

### Ce que chacun obtient

La même arborescence qu'en L1 (voir « Sorties (hors Git) » plus bas) :
- `data/processed/month=2025-09/` (chunks et journal des exclusions) ;
- `data/processed/complet_2025-09/`, `G1/`, `G2/` et `G3/` (`games`, `players` et `pairs` en Parquet) ;
- `data/processed/samples.json` ;
- `data/private/` (correspondance et clés).

Le script réécrit aussi `results/data/data_summary.json`. Avec les mêmes données, son contenu est
identique, donc `git status` reste propre.

**Ce qui ne doit jamais quitter votre machine** : ni dans Git, ni sur un Drive, ni dans un message.

| Élément | Contenu |
|---|---|
| `data/private/` | pseudonymes Lichess en clair, et clés d'échantillonnage |
| `.env` | le sel |
| `data/processed/` | données pseudonymisées, qu'on peut relier entre membres puisqu'elles ont le même sel |

### Règles d'éthique

- Les pseudonymes Lichess sont des **données personnelles** (RGPD). On les traite pour la recherche,
  et pour rien d'autre.
- **Aucun compte n'est nommé**, ni dans le dépôt, ni dans les figures, l'article ou les messages du
  groupe. Pour donner un exemple, on utilise son `hid`.
- `data/private/` est gardé jusqu'à la fin de l'étape L7, puis supprimé, au plus tard le 31/01/2027 :
  L7 étiquette aussi les comptes les mieux classés par les détecteurs, ce qui demande encore les
  pseudonymes. Les données sont conservées jusqu'au 31/01/2027.
- Les étiquettes (`data/labels/`) ne sont **jamais** lues par `strategies/`, `neo4j/` ou
  `experiments/`, ni importées dans Neo4j (section « Étiquettes (étape L2) »).
- Détails : [`docs/ethique.md`](../docs/ethique.md).

### Si `data.verify` échoue

`data.verify` compare vos données aux empreintes de référence, `results/data/samples_fingerprint.json`.

| Message | Cause probable | Que faire |
|---|---|---|
| `-- sel différent de la référence` (suivi de `OK`) | votre `SALT` n'est pas celui du groupe | Les échantillons sont justes, mais vos `hid` et `gid` ne correspondent pas à ceux des autres membres. Récupérez le bon sel, supprimez `data/processed/` et `data/private/`, puis relancez (2 h 30). |
| écart sur `parties`, `comptes`, `somme_…` ou `histogramme_n` | versions de paquets différentes | Comparez avec `produit_avec` dans la référence (Python 3.13.13, duckdb 2.0.1, pyarrow 26.0.1), puis installez ces versions : `python -m pip install duckdb==2.0.1 pyarrow==26.0.1`. |
| même type d'écart, avec les mêmes versions | le mois a changé sur Hugging Face (fichiers republiés) | Dans `data/processed/month=2025-09/_exclusions.json`, il faut 62 fichiers et 87 049 890 lignes lues au total. Sinon, prévenez le groupe. |
| `SHA-256 différent (même sel)` | versions de paquets différentes : l'écriture Parquet a changé | Installez les versions de la référence, puis relancez (seul `data.build` refait le travail). |
| `KO données absentes` | extraction ou construction incomplète | Relancez le script. |

---

## Données Lichess (étape L1)

Source : miroir Parquet `Lichess/standard-chess-games` sur Hugging Face (licence CC0), lu colonne par
colonne avec DuckDB (`hf://`). Les chiffres, les choix et les écarts sont dans
[`docs/data_card.md`](../docs/data_card.md) ; la protection des données dans
[`docs/ethique.md`](../docs/ethique.md).

| Fichier | Rôle |
|---|---|
| `config.py` | constantes : mois, filtres, graine publique, cibles, chemins |
| `hf.py` | liste des fichiers du miroir, connexion DuckDB (`httpfs`), reprises réseau |
| `pseudo.py` | `hid`, `gid` (HMAC-SHA256 avec le sel de `.env`), clé publique d'échantillonnage `k` |
| `inventory.py` | tâche 1 : mois disponibles, choix du mois, comparaison au nombre officiel |
| `pilot.py` | tâche 2 : pilote sur un fichier, règles de décision |
| `extract.py` | tâche 3 : extraction blitz pseudonymisée, fichier par fichier, avec reprise |
| `build.py` | tâches 4 et 5 : tables `games`, `players`, `pairs`, échantillons G1 ⊂ G2 ⊂ G3, indicateurs |
| `verify.py` | L1b : empreintes de vérification, comparées à `results/data/samples_fingerprint.json` |
| `../scripts/get_data.ps1`, `../scripts/get_data.sh` | L1b : reproduction en une commande (extraction, construction, vérification) |
| `label_sets.py` | L2 : ensembles de comptes à étiqueter (S0, S4, S1, S2, S3) |
| `label.py`, `../scripts/label_bg.ps1` | L2 : client d'étiquetage par l'API de Lichess, lancement détaché |
| `label_stats.py` | L2 : indicateurs de l'étiquetage (IC de Wilson, rapports de taux de Katz) |
| `prereg.py` | L0a : descriptifs pour le préenregistrement |

### Prérequis

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env      # puis remplir SALT : python -c "import secrets; print(secrets.token_hex(32))"
```

- **Chemin court.** Cloner le dépôt dans un chemin court, par exemple `C:\sujet3\`. Sous Windows, les
  chemins de plus de 260 caractères font échouer `pip`.
- **Sel.** Garder une copie du sel **hors du dépôt**. S'il est perdu, tous les `hid` et `gid` changent,
  et les étiquettes (L2) ne peuvent plus être reliées aux données. Les échantillons, eux, ne dépendent
  pas du sel.
- **Extension DuckDB.** Au premier lancement, DuckDB télécharge son extension `httpfs` depuis
  `extensions.duckdb.org`.

### Commandes et durées mesurées

Les durées ont été mesurées le 4 déc. 2026 sur Windows 11 (12 cœurs logiques, 23,7 Go de RAM), avec
DuckDB 2.0.1. Lancer les commandes depuis la racine du dépôt, dans cet ordre :

| Commande | Rôle | Durée mesurée |
|---|---|---|
| `python -m data.inventory` | mois disponibles, choix du mois, nombres officiels → `results/data/inventory.json` | 4 min 26 s (dont 4 min 14 s pour les pieds Parquet) |
| `python -m data.pilot` | pilote sur un fichier → `results/data/pilot.json` | lectures : 65 s (colonnes légères), puis 246 s et 171 s (deux lectures de `movetext`) |
| `python -m data.extract --month 2025-09` | extraction du mois (62 fichiers) | **2 h 26** (de 81 à 229 s par fichier) |
| `python -m data.build --month 2025-09` | mois complet, G1, G2, G3, `samples.json`, indicateurs | 16 min 08 s ; 19 min 08 s au second lancement |
| `python -m data.extract --month 2013-01` | graphe ancien (1 fichier) | 19 s |
| `python -m data.build --month 2013-01 --sans-echantillons` | tables de 2013-01, indicateurs | < 1 s |
| `python -m pytest -q` | 20 tests (avec les données) | 12 s |

Le pilote ne lit pas `movetext` à l'extraction : sa lecture était estimée à 177 min pour le mois, au-delà
du seuil de 90 min.

### Ressources

| Ressource | Mesure |
|---|---|
| Réseau, extraction de 2025-09 | 7,03 Go reçus par la machine (compteur de toutes les cartes réseau) |
| Disque, chunks `month=2025-09` | 1,18 Go |
| Disque, tables `complet_2025-09` | 2,0 Go |
| Disque, G1 + G2 + G3 | 0,22 Go |
| Disque, `data/private/` | 0,38 Go |
| Disque libre | 265,1 Go au pilote, 264,7 Go après toutes les sorties (règle d'arrêt : 40 Go) |
| Mémoire, `data.build` | limitée à 8 Go par `--memoire 8GB` ; DuckDB déverse le surplus dans `data/processed/_duckdb_tmp/` |

Pendant la construction de la table des joueurs, la RAM libre de la machine est descendue à 2 Go.

### Reprise après interruption

- `data.extract` traite les fichiers un par un. Chaque fichier écrit d'abord ses pseudonymes
  (`data/private/month=…/noms_XXXXX.parquet`), puis son entrée du journal
  (`data/processed/month=…/_exclusions.json`).
- Le chunk `chunk_XXXXX.parquet` vient **en dernier** : il est écrit en fichier temporaire, puis
  renommé. Un chunk présent est donc complet, et la relance le saute.
- **Après une interruption, relancer la même commande** : les fichiers `*.tmp` laissés sont réécrits.
  `data.build` se relance tel quel, car il réécrit toutes ses sorties.
- **Erreurs réseau transitoires** (429, 5xx, coupure). Elles sont réessayées avec un délai croissant :
  - par DuckDB : 8 essais, à partir de 2 s, délai doublé à chaque essai ;
  - puis par fichier : 6 essais, à partir de 30 s, délai doublé.

  Il y a au plus 4 requêtes simultanées vers Hugging Face (`threads = 4`).

### Sorties (hors Git)

```
data/
├── processed/
│   ├── month=AAAA-MM/chunk_XXXXX.parquet, _exclusions.json   # parties gardées, pseudonymisées
│   ├── complet_AAAA-MM/{games,players,pairs}.parquet          # mois complet
│   ├── G1/, G2/, G3/ {games,players,pairs}.parquet             # échantillons emboîtés (2025-09)
│   └── samples.json                                            # q, effectifs, SHA-256
├── labels/                                                     # L2 : jamais versionné, jamais monté, jamais lu par strategies/
│   └── labels.parquet          # hid, classe, champs gardés de l'API
└── private/                                                    # jamais versionné, jamais monté
    ├── mapping.parquet         # hid, username : seule table avec des pseudonymes en clair
    ├── sampling_keys.parquet   # hid, k
    ├── label_sets.parquet      # L2 : hid, ensemble, rang, décile, activité
    ├── label_state.parquet     # L2 : avancement de l'étiquetage
    └── month=AAAA-MM/noms_XXXXX.parquet
```

`data/private/` doit être supprimé **en entier** à la fin de L7, au plus tard le 31/01/2027 (voir
`docs/ethique.md`).

### Colonnes

**`games.parquet`** (triée par `t`, puis `gid`)

| Colonne | Contenu |
|---|---|
| `gid` | HMAC-SHA256(SALT, URL de la partie), 16 caractères hexadécimaux |
| `w`, `b` | `hid` des blancs et des noirs : HMAC-SHA256(SALT, pseudonyme en minuscules), 16 caractères |
| `t` | début de la partie (`TIMESTAMP` sans fuseau, valeurs UTC) |
| `res` | points des blancs : 1 ; 0,5 ; 0 |
| `w_elo`, `b_elo`, `w_rd`, `b_rd` | Elo avant la partie, variation d'Elo (`rd` parfois nul) |
| `base`, `inc` | cadence lue dans `TimeControl` (secondes) |
| `term` | `Termination` |
| `tourn` | `Event` contient `tournament`, `swiss` ou `arena` (casse ignorée) |

**`players.parquet`** : une ligne par `hid`, avec les colonnes suivantes : `n`, `points`,
`taux_victoire`, `somme_rd`, `elo_premier`, `elo_dernier`, `t_premier`, `t_dernier`, `adversaires`,
`concentration` (= max_v n_uv / n_u), `part_tournoi`.

**`pairs.parquet`** : une ligne par paire {u, v}, avec u < v. Les colonnes sont :

| Colonne | Contenu |
|---|---|
| `n` | nombre de parties de la paire |
| `s_u` | part des points de u |
| `a` | = \|2 s_u − 1\| |
| `d_u` | somme des `rd` de u contre v |
| `burst24` | nombre maximal de parties dans une fenêtre glissante [t ; t + 24 h], bornes incluses |
| `t_premier`, `t_dernier` | première et dernière partie |

Il n'y a pas de colonne `plies` ni `part_courtes` : la passe `movetext` a été jugée trop longue au
pilote (écart E2 de la fiche de données).

## Étiquettes (étape L2)

Les étiquettes disent ce que Lichess a fait des comptes : marqués pour violation des conditions
d'utilisation, fermés, introuvables ou sains. Elles servent **uniquement à évaluer** les détecteurs.

**Règle d'isolement.** `data/labels/` n'est jamais lu par `strategies/`, `neo4j/` ou `experiments/`,
jamais importé dans Neo4j et jamais monté dans Docker. `tests/test_isolation.py` le vérifie, et vérifie
aussi que `docker-compose.yml` ne monte ni `data/labels` ni `data/private`.

**Commandes** (depuis la racine, environnement virtuel activé) :

```powershell
python -m data.label_sets                    # ensembles S0, S4, S1, S2, S3 (≈ 15 s)
powershell -ExecutionPolicy Bypass -File scripts\label_bg.ps1   # client détaché, tous les ensembles
python -m data.label_stats                   # indicateurs, dès que S0, S4 et S1 sont étiquetés
python -m data.prereg --e1                   # relecture d'Event sur Hugging Face (≈ 1 h 30)
python -m data.prereg                        # descriptifs pour le préenregistrement (quelques secondes)
```

Le client seul, au premier plan : `python -m data.label --sets S0,S4,S1,S2,S3 --max 100000`.

Pour ajouter un ensemble sans jamais faire tourner deux clients (cas de S5) :
`powershell -ExecutionPolicy Bypass -File scripts\label_apres.ps1 -Sets S5`. Ce script attend, dans un
processus détaché, la fin du client en cours (verrou), puis lance `scripts\label_bg.ps1 -Sets S5`.

**Ensembles** (`python -m data.label_sets`, composition dans `results/data/label_sets.json`), tirés avec
la graine publique, dans cet ordre :

| Ensemble | Contenu | Comptes |
|---|---|---:|
| S0 | comptes des paires du mois avec n ≥ 10 et a ≥ 0,8 (candidats) | 2 959 |
| S4 | comptes des paires du mois avec n ≥ 10 et a ≤ 0,2 (témoins), 2 × \|S0\| tirés par décile d'activité comme S0 | 5 792 |
| S1 | base aléatoire : 1 000 comptes par décile d'activité | 10 000 |
| S2 | tous les comptes de G1 pas encore pris | 54 277 |
| S3 | comptes des paires du mois avec n ≥ 5 et a ≥ 0,8 pas encore pris | 19 042 |
| S5 | comptes des paires du mois avec n ≥ 10 et \|z\| > 3 pas encore pris (ajouté en L0 ; z du préenregistrement) | 181 |

**Cadence.** Une requête de 300 comptes au plus toutes les 47 s ; au plus 3 900 comptes par 10 min et
54 000 par 24 h. C'est sous la limite anonyme de Lichess, 4 500 par 10 min et 60 000 par jour, lue dans
son code source (voir `ia_log/L2.md`). Les 92 070 comptes demandent donc **deux jours** : environ
2 h 20 le premier jour (54 000 comptes), puis environ 1 h 40 le lendemain. S0, S4 et S1 sont finis en
50 min environ.

**Reprise.** Relancer la même commande reprend là où le client s'est arrêté. Les comptes déjà présents
dans `data/labels/labels.parquet` ne sont pas redemandés, et l'historique des requêtes est relu dans le
journal, pour respecter les fenêtres et l'attente après un 429. Un verrou (`data/private/label.lock`)
empêche deux clients en même temps.

**Suivre l'avancement** :

```powershell
Get-Content results\data\label_log.jsonl -Tail 3     # une ligne par requête : heure, taille, code HTTP
Get-Content data\private\label_run.log -Encoding UTF8 # sortie du client détaché
```

**Classes** (par priorité) : `marque` (`tosViolation`), `ferme` (`disabled`), `absent` (identifiant non
renvoyé), `sain`. L'API ne montre pas `tosViolation` pour un compte fermé : un compte fermé peut avoir
été marqué.

**`labels.parquet`** : `hid`, `classe`, `disabled`, `tosViolation` (vide si le compte est fermé),
`createdAt`, `title`, `blitz_games` (`perfs.blitz.games`), `requete_utc`. Rien d'autre : ni profil, ni
bio, ni pays, ni liens.

## Demi-coups (`plies`, décidé en L0)

Une passe sur `movetext` calcule le nombre de demi-coups de chaque partie gardée en L1 (écart E3,
préenregistrement section 1). Elle écrit des fichiers **séparés** : les chunks de L1, les échantillons et
leurs empreintes ne changent pas.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\plies_bg.ps1   # processus détaché, avec reprise et verrou
python -m data.plies --month 2025-09                            # même passe, au premier plan
python -m data.plies --month 2025-09 --couverture               # après la passe : chaque gid a-t-il un plies ?
```

- **Lecture** : seulement `Site` et `movetext` de chaque fichier Hugging Face, au plus 4 requêtes
  simultanées. `gid` est recalculé avec le sel, exactement comme en L1.
- **Comptage** (`data/plies.py`) : on retire les commentaires `{…}` et `;…`, les variantes `(…)`, les
  annotations `$n` et les numéros de coups, puis on compte les coups SAN. Le résultat final n'est pas
  compté. `tests/test_plies.py` vérifie la référence Python et l'expression SQL sur des cas écrits à la
  main.
- **Sortie** (hors Git) : `data/processed/month=2025-09/plies/chunk_XXXXX.parquet` (`gid`, `plies`), un
  fichier par chunk de L1, plus `_journal.json`. Un fichier déjà écrit est sauté à la relance.
- **Durée mesurée** le 5/12/2026 : environ 140 s par fichier, soit environ 2 h 30 pour le mois.
