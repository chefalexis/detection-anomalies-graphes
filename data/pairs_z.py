"""Calcul Python (DuckDB) de z_uv et de S1, indépendant de Neo4j : référence pour la parité (L3).

Définitions du préenregistrement (docs/preregistration.md, sections 2 et 5.2) :
- paire non orientée {u, v}, u < v (ordre des hid), valeurs vues du côté de u ;
- e = 1 / (1 + 10^((Elo_v − Elo_u)/400)) pour chaque partie, Elo du moment ; E = moyenne de e ;
- z_uv = (s_u − E) / sqrt(max(E(1 − E), 10⁻⁴) / n) ;
- c_uv = n / n_u, n_u = nombre de parties de u dans le graphe considéré ;
- S1(u) = max_v c_uv · max(0, z_uv), où z est vu du côté de u (z_vu = −z_uv) ; 0 si aucune paire ;
- S1₂(u) : la même grandeur restreinte aux paires répétées (n_uv ≥ 2) ; 0 si u n'en a aucune
  (préenregistrement, écart PR-4 : S_ref = S1₂, S1 en analyse de sensibilité).

    python -m data.pairs_z --base data/processed/G1       # résumé (agrégats seulement)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import duckdb
import pyarrow as pa

PLANCHER = 1e-4


def paires_z(c: duckdb.DuckDBPyConnection, games: str | Path) -> None:
    """Crée la table `pz` (u, v, n, s_u, E, z) à partir d'un games.parquet."""
    g = Path(games).as_posix()
    c.sql(f"""CREATE OR REPLACE TABLE pz AS
              WITH pg AS (SELECT least(w, b) AS u, greatest(w, b) AS v,
                                 CASE WHEN w < b THEN res ELSE 1 - res END AS pts_u,
                                 CASE WHEN w < b THEN w_elo ELSE b_elo END AS elo_u,
                                 CASE WHEN w < b THEN b_elo ELSE w_elo END AS elo_v
                          FROM read_parquet('{g}')),
                   agg AS (SELECT u, v, count(*) AS n, sum(pts_u) / count(*) AS s_u,
                                  avg(1 / (1 + pow(10, (elo_v - elo_u) / 400.0))) AS E
                           FROM pg GROUP BY u, v)
              SELECT u, v, n, s_u, E,
                     (s_u - E) / sqrt(greatest(E * (1 - E), {PLANCHER}) / n) AS z
              FROM agg""")


def score_s1(c: duckdb.DuckDBPyConnection, games: str | Path) -> pa.Table:
    """S1(u) et S1₂(u) pour tous les comptes du graphe (table hid, n_u, s1, s1_2), à partir de `pz`."""
    g = Path(games).as_posix()
    return c.sql(f"""
        WITH nu AS (SELECT hid, count(*) AS n_u FROM (SELECT w AS hid FROM read_parquet('{g}')
                                                      UNION ALL SELECT b FROM read_parquet('{g}')) GROUP BY hid),
             vues AS (SELECT u AS hid, n, z FROM pz UNION ALL SELECT v, n, -z FROM pz)
        SELECT nu.hid, nu.n_u, coalesce(max(vues.n / nu.n_u * greatest(vues.z, 0.0)), 0.0) AS s1,
               coalesce(max(vues.n / nu.n_u * greatest(vues.z, 0.0)) FILTER (WHERE vues.n >= 2), 0.0) AS s1_2
        FROM nu LEFT JOIN vues USING (hid)
        GROUP BY nu.hid, nu.n_u ORDER BY nu.hid""").arrow().read_all()


def resume(base: Path) -> dict:
    c = duckdb.connect()
    paires_z(c, base / "games.parquet")
    n, n10, z3 = c.sql("SELECT count(*), count(*) FILTER (WHERE n >= 10), "
                       "count(*) FILTER (WHERE n >= 10 AND abs(z) > 3) FROM pz").fetchall()[0]
    s1 = score_s1(c, base / "games.parquet")
    c.register("s1", s1)
    pos, mx, pos2, mx2 = c.sql("SELECT count(*) FILTER (WHERE s1 > 0), max(s1), count(*) FILTER (WHERE s1_2 > 0), "
                               "max(s1_2) FROM s1").fetchall()[0]
    c.close()
    return {"paires": n, "paires_n_ge_10": n10, "paires_n_ge_10_abs_z_gt_3": z3, "comptes": s1.num_rows,
            "comptes_s1_positif": pos, "s1_max": mx, "comptes_s1_2_positif": pos2, "s1_2_max": mx2}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", required=True, help="répertoire contenant games.parquet")
    print(json.dumps(resume(Path(ap.parse_args().base)), ensure_ascii=False))


if __name__ == "__main__":
    main()
