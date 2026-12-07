# Données G1 : parties de blitz Lichess, septembre 2025

Pour les membres du groupe. Ce document décrit **les données** (étapes L1, L1b et L3b) : d'où elles
viennent, ce qu'elles contiennent, comment elles ont été construites et comment s'en servir. Chaque
chiffre renvoie à sa source :
- **[DC]** [`data_card.md`](data_card.md) ;
- **[FP]** [`samples_fingerprint.json`](../results/data/samples_fingerprint.json) ;
- **[PD]** [`prereg_descriptifs.json`](../results/data/prereg_descriptifs.json) ;
- **[PR]** [`preregistration.md`](preregistration.md), section 1 et écarts PR-2 et PR-3 ;
- **[R]** recalculé sur les fichiers le 7/12/2026.

## 1. En bref

- **G1** est un échantillon de **250 835 parties de blitz** jouées sur Lichess en septembre 2025, entre
  **55 381 comptes** pseudonymisés [FP].
- Trois fichiers Parquet : `games` (une ligne par partie), `players` (une ligne par compte) et `pairs`
  (une ligne par paire de comptes qui se sont affrontés, soit 225 833 lignes) [FP].
- Un quatrième fichier, `plies.parquet` (nombre de demi-coups par partie), est à part.
- Les identifiants de compte (`hid`) et de partie (`gid`) dépendent d'un **sel secret**.
- **Règle d'or : ne mélangez jamais des fichiers produits avec des sels différents.**

## 2. Source

- **Base ouverte de Lichess** (`database.lichess.org`), sous licence **CC0** (domaine public). Ce sont
  les parties classées, en variante standard.
- **Lecture via le miroir Hugging Face** `Lichess/standard-chess-games`. C'est une copie de cette base
  en fichiers Parquet, rangés par partition `data/year=2025/month=09/` (`data/hf.py`).
- **Mois 2025-09** : 62 fichiers et 87 049 890 parties, soit exactement le nombre officiel de
  `counts.txt` [DC § 2-3]. C'était le dernier mois du miroir au 4/12/2026.
- **Lecture** : DuckDB (base SQL embarquée dans Python) lit les fichiers à distance (`hf://`, extension
  `httpfs`). Il ne lit que 15 colonnes : ni les coups (`movetext`), ni les ouvertures [DC § 1].
- **Durée** : 146,1 min (2 h 26) pour les 62 fichiers, avec au plus 4 requêtes simultanées ;
  7,03 Go reçus [DC § 5, `JOURNAL.md` du 4/12].

## 3. Pipeline

```mermaid
flowchart TD
    A["Hugging Face : Lichess/standard-chess-games<br/>2025-09, 62 fichiers, 87 049 890 parties"]
    B["Lecture par DuckDB, hf://, 15 colonnes"]
    C["Filtres : blitz, BOT, résultat *,<br/>auto-partie, Elo manquant"]
    D["Pseudonymisation : hid et gid"]
    E["Table du mois : complet_2025-09<br/>40 633 800 parties"]
    F["Échantillonnage par comptes<br/>clé k sous le seuil q, pour les deux joueurs"]
    G["G1 : games.parquet<br/>250 835 parties"]
    H["G1 : players.parquet et pairs.parquet"]
    I["G1 : plies.parquet<br/>demi-coups, passe movetext"]
    J["Neo4j : store g1"]
    A --> B --> C --> D --> E --> F --> G --> H
    G --> I
    G --> J
    I --> J
```

| Étape | Script et fonction | Commande |
|---|---|---|
| Lecture | `data/hf.py` : `fichiers_du_mois`, `connexion` ; `data/extract.py` : `traiter_fichier` | `python -m data.extract --month 2025-09` |
| Filtres | `data/extract.py` : `traiter_fichier` (colonne `motif`) ; règles dans `data/config.py` | même commande |
| Pseudonymisation | `data/pseudo.py` : `hid`, `gid`, `cle` | même commande |
| Table du mois | `data/build.py` : `construire`, `ecrire_tables` | `python -m data.build --month 2025-09` |
| Échantillonnage | `data/build.py` : `dichotomie`, `construire` | même commande |
| `players`, `pairs` | `data/build.py` : `ecrire_tables` | même commande |
| `plies` | `data/plies.py` : `passe`, puis une jointure (§ 11) | `python -m data.plies --month 2025-09` |
| Neo4j | `neo4j/export.py` : `exporter` ; `neo4j/import.py` : `importer` | `neo4j\import.ps1 -Store g1` (§ 10) |

## 4. Filtres

Une partie qui relève de plusieurs motifs est comptée dans le premier, dans l'ordre du tableau [DC § 5].

| Étape | Parties | Raison |
|---|---:|---|
| Lues | 87 049 890 | les 62 fichiers du mois |
| − non blitz | 46 254 738 | `Event` ne commence ni par `Rated Blitz` ni par `Blitz` |
| − BOT | 101 360 | un des joueurs a le titre `BOT` (programme) |
| − auto-partie | 0 | le même compte joue les deux camps |
| − résultat `*` | 59 992 | résultat hors de `1-0`, `0-1` et `1/2-1/2` (partie non terminée) |
| − Elo manquant | 0 | Elo d'un des joueurs absent |
| **= Gardées** | **40 633 800** | 1 171 590 comptes |
| G1 | 250 835 | échantillonnage par comptes (§ 6) |

- **Blitz.** La règle porte sur `Event` (regex `^(Rated )?Blitz `). Elle coïncide avec la cadence :
  durée estimée `base + 40 × inc` comprise dans [180 ; 480) s. On compte 0 désaccord [DC § 5].
- **Parties `Blitz swiss`.** Les tournois en système suisse s'écrivent `Blitz swiss <url>`, sans
  « Rated ». Ces 207 635 parties (0,51 %) sont **gardées** (écart L1-E1, décidé en [PR] section 1).
- **`rd` NULL compte pour 0** (PR-2). `rd` est la variation d'Elo due à la partie. Il est absent (NULL)
  pour 136 679 parties du mois (0,34 %), dont 23 277 parties suisses [PR, DC § 12.1, R].
- **Dans G1** : 922 parties ont un `rd` NULL [PR, R]. G1 contient 1 353 parties suisses, dont 153 sans
  `rd` [R, par jointure avec les `gid` suisses de `month=2025-09/_e1/`, fichiers locaux]. Dans G1,
  `w_rd` et `b_rd` sont toujours NULL ensemble [R].

## 5. Pseudonymisation

- `hid = HMAC-SHA256(SEL, pseudonyme en minuscules)`, tronqué aux 16 premiers caractères hexadécimaux.
  HMAC est une empreinte à clé : sans le sel, on ne peut ni la recalculer ni l'inverser.
- `gid = HMAC-SHA256(SEL, URL de la partie)`, tronqué de même (`data/pseudo.py`).
- Le **sel** (`SALT`) est une chaîne secrète, rangée dans `.env`. Il n'est pas dans le dépôt, et
  Marwane le transmet en privé.
- La table de correspondance `hid` ↔ pseudonyme reste dans `data/private/`, sur la machine qui a fait
  l'extraction. Elle n'est **jamais** partagée.

**Conséquences.**
- Avec un autre sel, tous les `hid` et tous les `gid` sont différents, même si les parties sont les mêmes.
- On ne mélange donc **jamais** des fichiers produits avec des sels différents : les jointures sur `hid`
  ou `gid` seraient vides ou fausses.
- **Pseudonymiser n'est pas anonymiser.** Les parties sources sont publiques. On peut retrouver une
  partie de G1 dans la base de Lichess par son heure (`t`, à la seconde) et les Elo des deux joueurs, et
  donc retrouver le pseudonyme derrière un `hid`. Les données restent des données personnelles
  ([`ethique.md`](ethique.md)).

## 6. Échantillonnage par comptes

- **Clé publique** : `k = int(SHA-256("lichess-sujet3-2026|" + pseudonyme en minuscules)[:16], 16) / 2^64`,
  un nombre entre 0 et 1 propre à chaque compte (`data/pseudo.py`, `cle`).
- Une partie est gardée si les **deux** joueurs ont `k < q`.
- `q` est trouvé par dichotomie pour viser la cible : 250 000 parties pour G1, à ±1 % [DC § 6].
- Les `q` croissent de G1 à G3, donc **G1 ⊂ G2 ⊂ G3**.
- Le tirage est **reproductible**, et **indépendant du sel** : `k` ne dépend que du pseudonyme.

| Échantillon | `q` | Parties | Comptes | Paires |
|---|---:|---:|---:|---:|
| G1 | 0,078125 | 250 835 | 55 381 | 225 833 |
| G2 | 0,15625 | 999 360 | 131 000 | 898 021 |
| G3 | 0,2734375 | 3 026 780 | 256 850 | 2 726 470 |

Source : [FP]. Le groupe travaille sur G1 ; G2 et G3 ne sont pas fournis ici.

**Pourquoi par comptes, et pas par jours ?**
- Deux comptes retenus gardent **toutes** leurs parties communes du mois. Les parties répétées entre
  deux comptes, cœur du sujet, sont donc entières.
- La distribution du nombre de parties par paire est conservée : `n` moyen 1,111 dans le mois comme
  dans G1 [DC § 7].
- Un tirage par jours couperait au contraire les séries de parties d'une même paire.

**Ce que cela coûte.**
- On garde environ q² des parties : 0,078125² ≈ 0,0061, et 250 835 / 40 633 800 ≈ 0,0062 [DC § 7].
- Un compte retenu ne garde qu'environ **q ≈ 7,8 %** de ses parties : celles contre d'autres comptes
  retenus. [[Q_COMPTE]]
- La **concentration** d'un compte (part de ses parties jouées contre son adversaire le plus fréquent)
  est donc gonflée. [[Q_CONC]] C'est une **limite à citer dans le rendu** (§ 13).

## 7. Contenu des fichiers

Tout est calculé **dans G1** et pas sur le mois. Par exemple, `players.n` compte les parties du compte
dans G1. Types relevés avec DuckDB, NULL comptés sur les fichiers [R].

**`games.parquet`** : 250 835 lignes, 13 colonnes, triées par (`t`, `gid`).

| Colonne | Type | Unité | Définition | NULL |
|---|---|---|---|---:|
| `gid` | string | — | identifiant de la partie (§ 5) | 0 |
| `w`, `b` | string | — | `hid` des blancs et des noirs | 0 |
| `t` | timestamp | UTC, à la seconde | début de la partie (`UTCDate` + `UTCTime`) | 0 |
| `res` | double | points | **points des blancs** : 1 victoire, 0,5 nulle, 0 défaite | 0 |
| `w_elo`, `b_elo` | int32 | points Elo | Elo des joueurs au moment de la partie | 0 |
| `w_rd`, `b_rd` | int32 | points Elo | **variation d'Elo** due à la partie (`RatingDiff`) | 922 |
| `base` | int32 | secondes | temps initial de chaque joueur | 0 |
| `inc` | int32 | secondes | incrément ajouté à chaque coup | 0 |
| `term` | string | — | **type de fin** (`Termination`) : `Normal`, `Time forfeit`, `Abandoned`… | 0 |
| `tourn` | bool | — | **partie de tournoi** : `Event` contient `tournament`, `swiss` ou `arena` | 0 |

| gid | w | b | t | res | w_elo | b_elo | w_rd | b_rd | base | inc | term | tourn |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| c2b1… | 4769… | dde3… | 2025-09-01 … | 1.0 | 1881 | 1979 | 7 | -8 | 180 | 2 | Normal | False |
| b1e7… | e594… | f5a3… | 2025-09-02 … | 0.0 | 1388 | 1366 | -6 | 6 | 180 | 0 | Normal | False |
| 7a0f… | 282f… | 6bdf… | 2025-09-02 … | 0.0 | 1491 | 1527 | -5 | 5 | 300 | 0 | Time forfeit | False |

Dans ces exemples, les identifiants sont tronqués à 4 caractères et `t` au jour (§ 5). La ligne 1 le
montre : `w_rd` et `b_rd` ne sont pas toujours opposés (+7 et −8).

**`players.parquet`** : 55 381 lignes, 12 colonnes, triées par `hid`.

| Colonne | Type | Unité | Définition | NULL |
|---|---|---|---|---:|
| `hid` | string | — | identifiant du compte | 0 |
| `n` | int64 | parties | parties du compte dans G1 | 0 |
| `points`, `taux_victoire` | double | points ; part | somme des points ; part des victoires | 0 |
| `somme_rd` | int64 | points Elo | somme des `rd` du compte ; NULL si tous ses `rd` sont NULL | 372 |
| `elo_premier`, `elo_dernier` | int32 | points Elo | Elo à la première et à la dernière partie de G1 | 0 |
| `t_premier`, `t_dernier` | timestamp | UTC | première et dernière partie | 0 |
| `adversaires` | int64 | comptes | adversaires distincts | 0 |
| `concentration` | double | part | `max_v n_uv / n_u` : part des parties jouées contre l'adversaire le plus fréquent | 0 |
| `part_tournoi` | double | part | part des parties de tournoi | 0 |

| hid | n | points | taux_victoire | somme_rd | elo_premier | elo_dernier | t_premier | t_dernier | adversaires | concentration | part_tournoi |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2384… | 9 | 3.0 | 0.333 | -15 | 1697 | 1721 | 2025-09-02 … | 2025-09-24 … | 9 | 0.111 | 0.111 |
| 2eeb… | 1 | 1.0 | 1.0 | 10 | 800 | 800 | 2025-09-21 … | 2025-09-21 … | 1 | 1.0 | 0.0 |
| 3346… | 11 | 4.0 | 0.364 | -31 | 1462 | 1465 | 2025-09-06 … | 2025-09-26 … | 11 | 0.091 | 0.0 |

**`pairs.parquet`** : 225 833 lignes, 9 colonnes, triées par (`u`, `v`). Une paire est non orientée. On
la range avec **`u < v`** (ordre des `hid`), et les valeurs sont **vues du côté de u**.

| Colonne | Type | Unité | Définition | NULL |
|---|---|---|---|---:|
| `u`, `v` | string | — | `hid` des deux comptes, `u < v` | 0 |
| `n` | int64 | parties | parties entre u et v | 0 |
| `s_u` | double | part | part des points de u | 0 |
| `a` | double | — | `|2 s_u − 1|` : 0 si équilibré, 1 si l'un gagne tout | 0 |
| `d_u` | int64 | points Elo | somme des `rd` de u contre v ; **NULL si tous les `rd` de la paire sont NULL** | 731 |
| `burst24` | int64 | parties | maximum de parties de la paire dans une fenêtre glissante de 24 h, bornes incluses | 0 |
| `t_premier`, `t_dernier` | timestamp | UTC | première et dernière partie de la paire | 0 |

| u | v | n | s_u | a | d_u | burst24 | t_premier | t_dernier |
|---|---|---|---|---|---|---|---|---|
| 03f7… | 7b00… | 2 | 0.0 | 1.0 | -10 | 1 | 2025-09-01 … | 2025-09-06 … |
| 05b6… | 5eb8… | 7 | 0.571 | 0.143 | 5 | 7 | 2025-09-03 … | 2025-09-03 … |
| 0850… | dc97… | 2 | 0.5 | 0.0 | -2 | 1 | 2025-09-05 … | 2025-09-13 … |

- **`d_u` NULL** : un `rd` NULL compte pour 0 (PR-2, PR-3). Lisez donc `coalesce(d_u, 0)`.
- **`E` et `z` ne sont pas dans le fichier.** `python -m data.pairs_z` les calcule (§ 10), et Neo4j les
  stocke sur la relation `PAIR` [PR, section 2] :
  - le score attendu de u dans une partie est `e = 1 / (1 + 10^((Elo_v − Elo_u)/400))` ;
  - `E` est la moyenne de `e` sur les parties de la paire ;
  - `z = (s_u − E) / sqrt(max(E(1 − E), 10⁻⁴) / n)` : c'est l'écart au score attendu selon l'Elo, avec
    un plancher de 10⁻⁴.
- **Vu du côté de v** : `s_v = 1 − s_u` et `z_vu = −z_uv`. `d_v` n'est pas `−d_u`, car les `rd` des deux
  camps ne sont pas opposés.

**`plies.parquet`** : 250 835 lignes, colonnes `gid` (string) et `plies` (int16, nombre de demi-coups),
0 NULL, triées par `gid`. On le joint à `games` par `gid`. Ce fichier n'est **pas sur GitHub** : il se
reçoit par le lien privé (exemples : `07f8…` 51 demi-coups, `0a8e…` 108, `0b85…` 15).

## 8. Chiffres clés de G1

| Indicateur | Valeur | Source |
|---|---|---|
| Parties par compte | médiane 4, q90 23, max 371 (moyenne 9,06) | [PD] C4, [R] |
| Paires selon `n` | 1 : 211 135 ; 2 : 10 610 ; 3–4 : 2 982 ; 5–9 : 918 ; 10–19 : 152 ; ≥ 20 : 36 (max 108) | [FP], [R] |
| Parties à moins de 20 demi-coups | 9 704 (3,87 %), dont 522 à 0 demi-coup (521 de tournoi) | [FP], [R] |
| Parties de tournoi | 23 709 (9,45 %) | [DC] § 7, [R] |
| Résultat | blancs 124 703 (49,7 %) ; nulles 10 625 (4,2 %) ; noirs 115 507 (46,0 %) | [R] |
| Cadences les plus jouées (minutes + secondes par coup) | 3+0 : 102 834 ; 5+0 : 69 738 ; 3+2 : 47 943 ; 5+3 : 27 091 | [R] |
| Période | du 2025-09-01 00:00:27 au 2025-09-30 23:59:32 (UTC) | [R] |
| Degré moyen | 8,16 adversaires distincts par compte | [DC] § 6 |

Répartition de `term` [DC § 12.2, R] : `Normal` 189 978 (75,74 %), `Time forfeit` 60 088 (23,96 %),
`Abandoned` 730 (0,29 %), `Insufficient material` 35, `Rules infraction` 4.

## 9. Vérifier qu'on a les bons fichiers

**Où sont-ils ?** Au 7/12/2026, les trois fichiers sont sur GitHub, branche **`processed`**, dossier
`data/`. Sur `main`, `data/processed/players.parquet` est correct, mais `games.parquet` et
`pairs.parquet` ne font que 2 octets : ne les prenez pas là. `plies.parquet` vient du lien privé.
Depuis la racine du dépôt (PowerShell) :

```powershell
git fetch origin processed
git archive --format=zip --output=g1.zip origin/processed data/games.parquet data/pairs.parquet data/players.parquet
Expand-Archive g1.zip -DestinationPath g1_tmp
New-Item -ItemType Directory -Force data\processed\G1 | Out-Null
Move-Item g1_tmp\data\*.parquet data\processed\G1\
Remove-Item -Recurse g1_tmp, g1.zip
Get-FileHash data\processed\G1\*.parquet -Algorithm SHA256 | ForEach-Object { "{0}  {1}" -f $_.Hash.ToLower(), (Split-Path $_.Path -Leaf) }
```

Avec bash : `git archive origin/processed data/games.parquet data/pairs.parquet data/players.parquet | tar -x --strip-components=1 -C data/processed/G1`
(après `mkdir -p data/processed/G1`), puis `sha256sum data/processed/G1/*.parquet`. Empreintes attendues :

```text
a72f39da93ac2f08d5c3d53e7adbd6f651374ad695ae6bced6668b3ab2830b02  games.parquet
2ec82634bb1c8d2b06bd0ee151b62741ddc943ec09287f35c3f6a30885ba31fc  pairs.parquet
15336a49c0f95dc8652c65cb81e380b8897768e81c4d46740c22c39fb6da478b  players.parquet
77b66cd27e6815d425dc8aa3301a75b91770cc2b469599920c17264c4daa20ed  plies.parquet
```

**`python -m data.verify`** compare vos données à [FP]. Il demande **toutes** les tables (mois complet,
G1, G2, G3) : avec G1 seul, il répond `KO  données absentes`. Le fichier de référence contient :
- une **partie indépendante du sel**, identique chez tout le monde. Pour le mois, G1, G2 et G3 : `q`,
  parties, comptes, paires, sommes de `w_elo`, `b_elo` et `res`, histogramme de `n`, et paires avec
  n ≥ 10 et a ≥ 0,8 ;
- une **partie dépendante du sel** : le SHA-256 de `games.parquet` pour G1, G2 et G3 ;
- l'**empreinte de contrôle du sel** `controle_sel = HMAC(SEL, "sel-de-controle")[:8]`. Elle dit si
  votre sel est celui de la référence, sans révéler le sel ;
- une entrée séparée pour `plies.parquet`, comparée seulement si le fichier est présent.

| Message | Sens |
|---|---|
| `OK` | tout concorde |
| `--  même sel que la référence : SHA-256 de games.parquet comparés` | votre sel est celui du groupe |
| `--  sel différent de la référence : SHA-256 non comparés…` | échantillons justes, mais vos `hid` et `gid` ne sont pas ceux du groupe |
| `--  G1/plies.parquet absent localement : non comparé…` | simple note, sans échec |
| `KO  n écart(s) avec la référence :` suivi de la liste | voir `data/README.md`, « Si `data.verify` échoue » |
| `KO  données absentes : lancer scripts/get_data.ps1…` | il manque une table (cas de G1 seul) |

**Avec G1 seul**, ce contrôle applique la partie indépendante du sel de `data.verify` à G1 (Python,
depuis la racine du dépôt) :

```python
import json
from pathlib import Path

import duckdb

from data.verify import mesures

ref = json.loads(Path("results/data/samples_fingerprint.json").read_text(encoding="utf-8"))
attendu = {k: v for k, v in ref["independant_du_sel"]["G1"].items() if k != "q"}
obtenu = mesures(duckdb.connect(), Path("data/processed/G1"))
print("G1 conforme à la référence" if obtenu == attendu else
      {k: (attendu[k], obtenu.get(k)) for k in attendu if attendu[k] != obtenu.get(k)})
# Sortie : G1 conforme à la référence
```

## 10. Utiliser les données

Les extraits se lancent depuis la racine du dépôt, dans le venv (`requirements.txt`). Ils ont été
exécutés avec Python 3.13, DuckDB 2.0.1, pyarrow 26.0.1 et pandas 3.1.2. Les sorties sont abrégées.

**Lire avec pandas**

```python
import pandas as pd

G1 = "data/processed/G1/"
games = pd.read_parquet(G1 + "games.parquet")
players = pd.read_parquet(G1 + "players.parquet")
pairs = pd.read_parquet(G1 + "pairs.parquet")
print(games.shape, players.shape, pairs.shape)
print(games["term"].value_counts())
# (250835, 13) (55381, 12) (225833, 9)
# Normal 189978 ; Time forfeit 60088 ; Abandoned 730 ; Insufficient material 35 ; Rules infraction 4
```

**Lire avec DuckDB** (SQL directement sur le fichier)

```python
import duckdb

c = duckdb.connect()
print(c.sql("""SELECT count(*) AS parties, min(t) AS debut, max(t) AS fin,
                      round(avg(tourn::INT), 4) AS part_tournoi
               FROM 'data/processed/G1/games.parquet'"""))
# parties 250835 | debut 2025-09-01 00:00:27 | fin 2025-09-30 23:59:32 | part_tournoi 0.0945
```

**Recalculer les parties par compte depuis `games`**

```python
import duckdb

c = duckdb.connect()
c.sql("""CREATE TABLE n_calcule AS
         SELECT hid, count(*) AS n
         FROM (SELECT w AS hid FROM 'data/processed/G1/games.parquet'
               UNION ALL
               SELECT b FROM 'data/processed/G1/games.parquet')
         GROUP BY hid""")
print(c.sql("""SELECT count(*) AS comptes, median(n) AS mediane,
                      quantile_disc(n, 0.9) AS q90, max(n) AS max
               FROM n_calcule"""))
print(c.sql("""SELECT count(*) AS differences_avec_players
               FROM n_calcule JOIN 'data/processed/G1/players.parquet' p USING (hid)
               WHERE n_calcule.n <> p.n"""))
# comptes 55381 | mediane 4.0 | q90 23 | max 371
# differences_avec_players 0
```

**Retrouver une ligne de `pairs` depuis `games`** (et calculer `E` et `z`)

```python
import duckdb

c = duckdb.connect()
G = "data/processed/G1/"
# Une paire de pairs.parquet : la première (par u, puis v) qui a joué 5 fois
u, v, n, s_u, d_u = c.sql(f"""SELECT u, v, n, s_u, d_u FROM '{G}pairs.parquet'
                              WHERE n = 5 ORDER BY u, v LIMIT 1""").fetchall()[0]
# La même paire, recalculée depuis games.parquet, vue du côté de u
r = c.execute(f"""
    SELECT count(*) AS n,
           avg(CASE WHEN w = $u THEN res ELSE 1 - res END) AS s_u,
           sum(CASE WHEN w = $u THEN w_rd ELSE b_rd END) AS d_u,
           avg(1 / (1 + pow(10, (CASE WHEN w = $u THEN b_elo - w_elo
                                      ELSE w_elo - b_elo END) / 400))) AS E
    FROM '{G}games.parquet'
    WHERE (w = $u AND b = $v) OR (w = $v AND b = $u)""", {"u": u, "v": v}).fetchall()[0]
E = r[3]
z = (r[1] - E) / (max(E * (1 - E), 1e-4) / r[0]) ** 0.5
print(f"pairs.parquet : u = {u[:4]}…, v = {v[:4]}…, n = {n}, s_u = {s_u}, d_u = {d_u}")
print(f"recalculé     : n = {r[0]}, s_u = {r[1]}, d_u = {r[2]}, E = {E:.4f}, z = {z:.3f}")
# pairs.parquet : u = 0014…, v = 91ed…, n = 5, s_u = 0.2, d_u = -14
# recalculé     : n = 5, s_u = 0.2, d_u = -14, E = 0.4502, z = -1.124
```

**Joindre `plies`** (sans le fichier, DuckDB répond `No files found that match the pattern`)

```python
import duckdb

c = duckdb.connect()
print(c.sql("""SELECT count(*) AS parties, count(pl.plies) AS avec_plies,
                      count(*) FILTER (WHERE pl.plies < 20) AS moins_de_20,
                      median(pl.plies) AS mediane
               FROM 'data/processed/G1/games.parquet' g
               LEFT JOIN 'data/processed/G1/plies.parquet' pl USING (gid)"""))
# parties 250835 | avec_plies 250835 | moins_de_20 9704 | mediane 64.0
```

**`E` et `z` pour toutes les paires** : `python -m data.pairs_z --base data/processed/G1` affiche
`"paires": 225833, "paires_n_ge_10": 188, "paires_n_ge_10_abs_z_gt_3": 1, …` (n'écrit aucun fichier).

**Charger G1 dans Neo4j** : voir [`neo4j/README.md`](../neo4j/README.md). Il faut Docker Desktop,
`NEO4J_PASSWORD` dans `.env`, ainsi que `games.parquet` et `plies.parquet` dans `data/processed/G1/`.

```powershell
powershell -ExecutionPolicy Bypass -File neo4j\import.ps1 -Store g1
# [[NEO4J_SORTIE]]
```

## 11. Régénérer soi-même G1

`scripts\get_data.ps1` (Windows) ou `scripts/get_data.sh` (macOS, Linux) enchaîne l'extraction, la
construction et la vérification. Marche à suivre complète : [`data/README.md`](../data/README.md),
« Récupérer les données Lichess ».

```powershell
powershell -ExecutionPolicy Bypass -File scripts\get_data.ps1
# [[GET_DATA_SORTIE]]
```

- **Prérequis** : Python 3.13, et un **sel** dans `.env` (celui du groupe, ou le vôtre). `HF_TOKEN` est
  facultatif : la ligne existe dans `.env.example`, mais aucun script ne la lit.
- **Durée** : 2 h 26 pour l'extraction, 16 à 19 min pour `data.build`, moins d'une minute pour
  `data.verify` ([DC § 5-6], `data/README.md`).
- **Ressources** : environ 3,8 Go sur disque, plus les fichiers temporaires de DuckDB ; jusqu'à 8 Go de
  RAM (`-Memoire 4GB` sur une machine à 8 Go) ; environ 7 Go téléchargés.
- **Identique chez tous** : la partie indépendante du sel (mêmes parties, comptes et paires).
- **Différent si le sel diffère** : les `hid`, les `gid` et les octets des fichiers (l'ordre des lignes à
  `t` égal suit `gid`).
- **`plies.parquet`** : `python -m data.plies --month 2025-09` (6 h 44 mesurées, dont environ 4 h de
  veille du PC [DC § 13]), puis la jointure ci-dessous. Avec le même sel, elle redonne le fichier à
  l'octet près (SHA-256 `77b66cd2…`).

```python
import duckdb

duckdb.sql("""
    COPY (SELECT gid, p.plies
          FROM 'data/processed/G1/games.parquet' g
          JOIN read_parquet('data/processed/month=2025-09/plies/chunk_*.parquet') p USING (gid)
          ORDER BY gid)
    TO 'data/processed/G1/plies.parquet' (FORMAT parquet, COMPRESSION zstd)""")
```

## 12. Ce qui n'est pas fourni, et pourquoi

| Élément | Pourquoi |
|---|---|
| Le sel (`.env`) | il permettrait de relier `hid` et pseudonymes ; transmis en privé, jamais par GitHub |
| `data/private/` (correspondance, clés `k`) | seul endroit avec des pseudonymes en clair ; supprimé au plus tard le 31/01/2027 |
| Étiquettes de l'API Lichess (`data/labels/`) | décisions de modération de Lichess, publiées seulement en agrégat |
| Vérité terrain, graphes injectés, scores | produits des étapes L4 à L6, régénérables par le code ; ils ne décrivent pas les données |
| G2, G3 et le mois complet | trop volumineux ; régénérables (§ 11) |

Détails : [`ethique.md`](ethique.md).

## 13. Limites à citer dans le rendu

- **Un seul mois (2025-09), blitz seulement.** Les autres cadences et les autres mois ne sont pas vus.
- **Biais de l'échantillonnage par comptes** : chaque compte ne garde qu'environ 7,8 % de ses parties,
  ce qui gonfle les concentrations (§ 6).
- **Parties sans `rd`** : 922 parties de G1, dont 153 suisses, ont un `rd` NULL, compté comme 0 (PR-2).
- **Pseudonymiser n'est pas anonymiser** (§ 5).
- **Le farming naturel est quasi absent de G1** : 188 paires ont n ≥ 10, dont **1 seule** avec |z| > 3
  [R, `python -m data.pairs_z`]. Les anomalies doivent donc être injectées.

## 14. Licence et citation

Les parties viennent de la base de Lichess, publiée sous licence **CC0** (domaine public). Citation
suggérée :

> Données : base ouverte de Lichess (database.lichess.org, licence CC0), parties de blitz de
> septembre 2025, lues via le miroir Hugging Face `Lichess/standard-chess-games`. Échantillon G1
> (250 835 parties, 55 381 comptes) tiré par comptes et pseudonymisé par le groupe.

## 15. Glossaire et FAQ

| Terme | Sens |
|---|---|
| `hid` | identifiant pseudonyme d'un compte (16 caractères hexadécimaux) |
| `gid` | identifiant pseudonyme d'une partie |
| Elo | classement d'un joueur ; un écart de 400 points donne environ 91 % de score attendu au plus fort |
| `rd` | variation d'Elo due à une partie (`RatingDiff`) |
| Demi-coup | un coup d'un seul camp ; 20 demi-coups = 10 coups par camp |
| Paire | deux comptes qui se sont affrontés au moins une fois dans G1 |
| `burst24` | plus grand nombre de parties d'une paire en 24 h glissantes |
| `z` | écart entre le score réel et le score attendu selon l'Elo, en écarts-types |
| Sel | secret mêlé au calcul des `hid` et `gid` |
| HMAC | empreinte cryptographique à clé (ici SHA-256 avec le sel) |

**Pourquoi mes `hid` sont-ils différents de ceux du groupe ?** Votre sel n'est pas celui du groupe.
`data.verify` l'indique (« sel différent »). Les échantillons restent justes.

**Pourquoi `d_u` est-il parfois NULL ?** Les 731 paires concernées n'ont que des parties sans `rd`.
Lisez `coalesce(d_u, 0)` (PR-3).

**Pourquoi `plies` est-il à part ?** Les coups n'étaient pas lus à l'extraction. Ils ont été ajoutés par
une passe de 6 h 44, sans modifier `games.parquet` (même SHA-256 avant et après [DC § 13]).

**Pourquoi `data.verify` répond-il « données absentes » ?** Il demande le mois complet, G1, G2 et G3.
Avec G1 seul, utilisez le contrôle Python du § 9.

**Où sont `E` et `z` ?** Ils ne sont pas dans `pairs.parquet` : `python -m data.pairs_z` ou Neo4j.

**Peut-on publier un exemple de compte ?** Par son `hid` tronqué seulement, jamais par pseudonyme
([`ethique.md`](ethique.md)).
