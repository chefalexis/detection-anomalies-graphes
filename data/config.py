"""Constantes de l'étape L1 (données Lichess) : source, mois, filtres, échantillons, chemins.

Toute valeur ici est une décision du concepteur (prompt L1) ou une mesure du pilote ; les écarts
sont signalés dans docs/data_card.md.
"""
from __future__ import annotations

from pathlib import Path

# --- Chemins -------------------------------------------------------------------------------
RACINE = Path(__file__).resolve().parents[1]
DATA = RACINE / "data"
RAW = DATA / "raw"                    # repli : fichiers bruts téléchargés un par un (ignoré par Git)
PROCESSED = DATA / "processed"        # tables pseudonymisées (ignoré par Git)
PRIVATE = DATA / "private"            # pseudonymes en clair et clés d'échantillonnage (ignoré, non monté)
RESULTS_DATA = RACINE / "results" / "data"   # agrégats versionnés, sans aucun identifiant

# --- Source ----------------------------------------------------------------------------------
HF_REPO = "Lichess/standard-chess-games"     # miroir Parquet, licence CC0
HF_RACINE = f"hf://datasets/{HF_REPO}/data"  # partitions data/year=YYYY/month=MM/*.parquet
COUNTS_URL = "https://database.lichess.org/standard/counts.txt"
HF_THREADS = 4          # au plus 4 téléchargements simultanés vers Hugging Face

# --- Choix du mois (décision 2) ----------------------------------------------------------------
MOIS_MAX = "2026-08"    # au moins 3 mois de modération avant aujourd'hui
MOIS_EXCLUS = {
    "2021-03": "résultats erronés selon Lichess",
    "2024-10": "bogue signalé sur movetext",
}
MOIS = "2025-09"        # résultat de la règle (data/inventory.py) : dernier mois du miroir au 4 déc. 2026
MOIS_ANCIEN = "2013-01"  # graphe ancien de comparaison (tâche 4.5)

# --- Colonnes lues (projection) --------------------------------------------------------------
COLONNES_LEGERES = [
    "Event", "Site", "White", "Black", "Result", "WhiteTitle", "BlackTitle", "WhiteElo", "BlackElo",
    "WhiteRatingDiff", "BlackRatingDiff", "UTCDate", "UTCTime", "TimeControl", "Termination",
]

# --- Décisions du pilote (data/pilot.py, results/data/pilot.json) ----------------------------
# Passe movetext estimée à 177 min (> 90 min) : pas de demi-coups ; parties courtes repérées par
# Termination seule (écart noté dans docs/data_card.md).
CALCUL_PLIES = False

# --- Filtres (décisions 3 et 4) --------------------------------------------------------------
# Blitz : décision « Event commence par `Rated Blitz` ». Au pilote, les parties de système suisse
# s'écrivent « Blitz swiss <url> », sans « Rated » (toutes les parties du miroir sont classées : le
# total égale le nombre officiel de parties classées). On garde donc aussi le préfixe « Blitz » :
# écart signalé, et compté à part dans le journal (`gardees_sans_prefixe_rated`).
SQL_BLITZ = r"regexp_matches(Event, '^(Rated )?Blitz ')"
# Ordre des motifs : une partie relevant de plusieurs motifs est comptée dans le premier.
MOTIFS_EXCLUSION = ["non_blitz", "bot", "auto_partie", "resultat_inconnu", "elo_manquant"]
TITRE_BOT = "BOT"
BLITZ_MIN_S, BLITZ_MAX_S = 180, 480   # durée estimée base + 40 × inc dans [180 ; 480) : blitz
MOTS_TOURNOI = ("tournament", "swiss", "arena")   # `tourn` : Event contient l'un d'eux (casse ignorée)

# Demi-coups : on retire les commentaires { … } (horloges, évaluations), puis on compte les jetons
# qui commencent par une lettre de coup SAN (a-h, N, B, R, Q, K, O-O). Numéros et résultat commencent
# par un chiffre et ne sont pas comptés.
SQL_PLIES = (r"len(regexp_extract_all(regexp_replace(movetext, '\{[^}]*\}', '', 'g'), "
             r"'(^|\s)[a-hNBRQKO]'))")

# Partie « courte » (part de parties courtes, si les demi-coups sont calculés) : moins de 20 demi-coups,
# soit moins de 10 coups par camp. Seuil NON fixé par le prompt L1 : choisi ici, signalé comme écart.
SEUIL_COURTE_PLIES = 20

# --- Échantillons (décision 6) ---------------------------------------------------------------
GRAINE_PUBLIQUE = "lichess-sujet3-2026|"   # k = int(SHA-256(GRAINE + pseudo minuscule)[:16], 16) / 2**64
CIBLES = {"G1": 250_000, "G2": 1_000_000, "G3": 3_000_000}
TOLERANCE = 0.05          # ±5 % autour de la cible
PRECISION_DICHOTOMIE = 0.01   # la dichotomie s'arrête à ±1 % de la cible (bien dans les ±5 %)

# --- Indicateurs J3 (tâche 5) ----------------------------------------------------------------
FARMING_N, FARMING_A = 10, 0.8   # paires « de type farming » : n ≥ 10 et a ≥ 0,8
BURST_MIN = 10                   # paires avec burst24 ≥ 10
SEUILS_N = (5, 20)               # seuils de sensibilité
