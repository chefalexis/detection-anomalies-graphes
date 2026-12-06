
"""Export des données prétraitées en CSV pour Neo4j.
Entrée :
    data/preprocessed/games.parquet
Sortie :
    data/neo4j_import/players.csv
    data/neo4j_import/played.csv
    data/neo4j_import/_manifest.json
    
- Nœuds `Player` : hid:ID(Player), n_games:int (parties du compte dans l'échantillon),
  elo_med:int (partie entière de l'Elo médian du compte dans l'échantillon).
- Relations `PLAYED` (blancs → noirs) : gid, t:datetime (UTC), res:float (points des blancs), w_elo,
  b_elo, w_rd, b_rd (variation d'Elo ; NULL compté comme 0), rd_absent:boolean (w_rd ou b_rd était
  NULL), base, inc, term, tourn:boolean.
Aucune étiquette, aucune vérité terrain, aucun pseudonyme : seulement des hid et des gid.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

import duckdb

from commun import IMPORT, RACINE
# Chemins des données
SOURCE = RACINE / "data" / "preprocessed" / "games.parquet"
SORTIE = IMPORT

def sha256(chemin: Path) -> str:
    """Calcule l'empreinte SHA-256 d'un fichier."""
    h = hashlib.sha256()
    with chemin.open("rb") as fichier:
        for bloc in iter(lambda: fichier.read(1024 * 1024), b""):
            h.update(bloc)
    return h.hexdigest()

def exporter() -> dict:
    """Génère les CSV des joueurs et des parties."""
    if not SOURCE.exists():
        raise FileNotFoundError(f"Source introuvable : {SOURCE}")
    SORTIE.mkdir(parents=True, exist_ok=True)
    source = SOURCE.as_posix()
    debut = time.perf_counter()

    connexion = duckdb.connect()
    try:
        connexion.sql("SET preserve_insertion_order = true")
        def copier(requete: str, nom: str) -> Path:
            """Exporte une requête DuckDB en CSV."""
            cible = SORTIE / nom
            temporaire = SORTIE / f"{nom}.tmp"
            try:
                connexion.execute(
                    f"""
                    COPY ({requete})
                    TO '{temporaire.as_posix()}'
                    (FORMAT CSV, HEADER TRUE, DELIMITER ',')
                    """
                )
                os.replace(temporaire, cible)
            finally:
                if temporaire.exists():
                    temporaire.unlink()
            return cible
        # Nœuds Player
        joueurs = copier(
            f"""
            SELECT
                hid AS "hid:ID(Player)",
                COUNT(*)::INTEGER AS "n_games:int",
                FLOOR(MEDIAN(elo))::INTEGER AS "elo_med:int"
            FROM (
                SELECT w AS hid, w_elo AS elo
                FROM read_parquet('{source}')

                UNION ALL

                SELECT b AS hid, b_elo AS elo
                FROM read_parquet('{source}')
            )
            GROUP BY hid
            ORDER BY hid
            """,
            "players.csv",
        )
        # Relations PLAYED : joueur blanc vers joueur noir
        parties = copier(
            f"""
            SELECT
                w AS ":START_ID(Player)",
                b AS ":END_ID(Player)",
                gid,
                STRFTIME(t, '%Y-%m-%dT%H:%M:%SZ') AS "t:datetime",
                res::DOUBLE AS "res:float",
                w_elo AS "w_elo:int",
                b_elo AS "b_elo:int",
                COALESCE(w_rd, 0) AS "w_rd:int",
                COALESCE(b_rd, 0) AS "b_rd:int",
                (w_rd IS NULL OR b_rd IS NULL) AS "rd_absent:boolean",
                base AS "base:int",
                inc AS "inc:int",
                term,
                tourn AS "tourn:boolean",
                'PLAYED' AS ":TYPE"
            FROM read_parquet('{source}')
            ORDER BY t, gid
            """,
            "played.csv",
        )
        # Effectifs
        n_joueurs, n_parties, n_absents = connexion.sql(
            f"""
            SELECT
                (
                    SELECT COUNT(*)
                    FROM (
                        SELECT w AS hid FROM read_parquet('{source}')
                        UNION
                        SELECT b AS hid FROM read_parquet('{source}')
                    )
                ),
                (SELECT COUNT(*) FROM read_parquet('{source}')),
                (
                    SELECT COUNT(*)
                    FROM read_parquet('{source}')
                    WHERE w_rd IS NULL OR b_rd IS NULL
                )
            """
        ).fetchone()
    finally:
        connexion.close()
    # Manifeste de l'export
    manifeste = {
        "source": "data/preprocessed/games.parquet",
        "sha256_source": sha256(SOURCE),
        "players": n_joueurs,
        "played": n_parties,
        "played_rd_absent": n_absents,
        "sha256": {
            "players.csv": sha256(joueurs),
            "played.csv": sha256(parties),
        },
        "octets": {
            "players.csv": joueurs.stat().st_size,
            "played.csv": parties.stat().st_size,
        },
        "duree_s": round(time.perf_counter() - debut, 1),
    }
    (SORTIE / "_manifest.json").write_text(
        json.dumps(manifeste, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifeste


def main() -> None:
    manifeste = exporter()
    print(
        f"Export terminé : {manifeste['players']} joueurs, "
        f"{manifeste['played']} parties, "
        f"{manifeste['duree_s']} secondes."
    )


if __name__ == "__main__":
    main()
