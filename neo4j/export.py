"""Export des échantillons en CSV pour `neo4j-admin database import full` (L3).

    python neo4j/export.py --sample G1            # ou G2, G3 ; --tous pour les trois

Entrées : data/processed/<G>/games.parquet (L1) et data/processed/<G>/plies.parquet (L3b). Sortie : data/neo4j_import/<G>/players.csv, played.csv
et _manifest.json (effectifs, SHA-256 des CSV et du Parquet source), hors Git.

- Nœuds `Player` : hid:ID(Player), n_games:int (parties du compte dans l'échantillon),
  elo_med:int (partie entière de l'Elo médian du compte dans l'échantillon).
- Relations `PLAYED` (blancs → noirs) : gid, t:datetime (UTC), res:float (points des blancs), w_elo,
  b_elo, w_rd, b_rd (variation d'Elo ; NULL compté comme 0), rd_absent:boolean (w_rd ou b_rd était
  NULL), base, inc, term, tourn:boolean, plies:int (demi-coups, jointure sur gid avec plies.parquet).
Aucune étiquette, aucune vérité terrain, aucun pseudonyme : seulement des hid et des gid.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commun import IMPORT, RACINE  # noqa: E402

import duckdb  # noqa: E402

PROCESSED = RACINE / "data" / "processed"


def sha256(chemin: Path) -> str:
    h = hashlib.sha256()
    with chemin.open("rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def exporter(echantillon: str, base: Path = PROCESSED, sortie: Path = IMPORT, nom_sortie: str | None = None) -> dict:
    g = (base / echantillon / "games.parquet").as_posix()
    pl = base / echantillon / "plies.parquet"
    if not pl.exists():
        raise SystemExit(f"{pl} absent : écrire d'abord plies.parquet (L3b) ou le recevoir par le lien privé")
    p = pl.as_posix()
    rep = sortie / (nom_sortie or echantillon)
    rep.mkdir(parents=True, exist_ok=True)
    c = duckdb.connect()
    c.sql("SET preserve_insertion_order = true")
    t0 = time.perf_counter()

    def copier(requete: str, nom: str) -> Path:
        cible = rep / nom
        tmp = rep / (nom + ".tmp")
        c.sql(f"COPY ({requete}) TO '{tmp.as_posix()}' (FORMAT csv, HEADER true, DELIMITER ',', QUOTE '\"')")
        os.replace(tmp, cible)
        return cible

    joueurs = copier(f"""
        SELECT hid AS "hid:ID(Player)", count(*)::INTEGER AS "n_games:int",
               floor(median(elo))::INTEGER AS "elo_med:int"
        FROM (SELECT w AS hid, w_elo AS elo FROM read_parquet('{g}')
              UNION ALL SELECT b, b_elo FROM read_parquet('{g}'))
        GROUP BY hid ORDER BY hid""", "players.csv")
    parties = copier(f"""
        SELECT w AS ":START_ID(Player)", b AS ":END_ID(Player)", gid,
               strftime(t, '%Y-%m-%dT%H:%M:%SZ') AS "t:datetime",
               res::DOUBLE AS "res:float", w_elo AS "w_elo:int", b_elo AS "b_elo:int",
               coalesce(w_rd, 0) AS "w_rd:int", coalesce(b_rd, 0) AS "b_rd:int",
               (w_rd IS NULL OR b_rd IS NULL) AS "rd_absent:boolean",
               base AS "base:int", inc AS "inc:int", term, tourn AS "tourn:boolean",
               pl.plies::INTEGER AS "plies:int", 'PLAYED' AS ":TYPE"
        FROM read_parquet('{g}') LEFT JOIN read_parquet('{p}') pl USING (gid) ORDER BY t, gid""", "played.csv")
    sans_plies = c.sql(f"SELECT count(*) FROM read_parquet('{g}') ANTI JOIN read_parquet('{p}') USING (gid)").fetchall()[0][0]
    if sans_plies:
        raise RuntimeError(f"{sans_plies} parties de {echantillon} sans plies")
    n_joueurs, n_parties, n_absents = c.sql(f"""
        SELECT (SELECT count(*) FROM (SELECT w FROM read_parquet('{g}') UNION SELECT b FROM read_parquet('{g}'))),
               (SELECT count(*) FROM read_parquet('{g}')),
               (SELECT count(*) FILTER (WHERE w_rd IS NULL OR b_rd IS NULL) FROM read_parquet('{g}'))""").fetchall()[0]
    c.close()
    try:
        source = (base / echantillon / "games.parquet").resolve().relative_to(RACINE.resolve()).as_posix()
    except ValueError:
        source = "(hors du dépôt)"
    manifeste = {"echantillon": echantillon, "source": source,
                 "sha256_source": sha256(base / echantillon / "games.parquet"),
                 "sha256_plies": sha256(pl),
                 "players": n_joueurs, "played": n_parties, "played_rd_absent": n_absents,
                 "sha256": {"players.csv": sha256(joueurs), "played.csv": sha256(parties)},
                 "octets": {"players.csv": joueurs.stat().st_size, "played.csv": parties.stat().st_size},
                 "duree_s": round(time.perf_counter() - t0, 1)}
    (rep / "_manifest.json").write_text(json.dumps(manifeste, ensure_ascii=False, indent=1) + "\n",
                                       encoding="utf-8", newline="\n")
    return manifeste


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sample", choices=("G1", "G2", "G3"))
    ap.add_argument("--tous", action="store_true")
    a = ap.parse_args()
    for e in (("G1", "G2", "G3") if a.tous else (a.sample,)):
        if e is None:
            raise SystemExit("préciser --sample G1|G2|G3 ou --tous")
        m = exporter(e)
        print(f"{e} : {m['players']} comptes, {m['played']} parties ({m['played_rd_absent']} avec rd absent), "
              f"{m['duree_s']} s")


if __name__ == "__main__":
    main()
