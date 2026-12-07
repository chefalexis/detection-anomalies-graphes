"""Tâche 4 et 5 : tables agrégées (parties, joueurs, paires), échantillons G1 ⊂ G2 ⊂ G3, indicateurs.

    python -m data.build --month 2025-09                       # mois complet, puis G1, G2, G3
    python -m data.build --month 2013-01 --sans-echantillons   # graphe ancien, mois complet seul

Entrée : data/processed/month=AAAA-MM/chunk_*.parquet (data.extract) et
data/private/sampling_keys.parquet (hid, k). Sorties, toutes hors Git :
- data/processed/complet_AAAA-MM/{games,players,pairs}.parquet ;
- data/processed/G1|G2|G3/{games,players,pairs}.parquet et data/processed/samples.json (q, effectifs) ;
- results/data/data_summary.json (versionné) : agrégats seulement, aucun identifiant.

Échantillons (décision 6) : une partie est gardée si les clés publiques k de ses deux joueurs sont < q.
q est trouvé par dichotomie sur [0, 1] pour chaque cible. Comme q1 < q2 < q3, G1 ⊂ G2 ⊂ G3.
Les égalités de tri sont départagées par t puis gid, jamais par hid seul.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import duckdb

from data.config import (BURST_MIN, CIBLES, FARMING_A, FARMING_N, PRECISION_DICHOTOMIE, PRIVATE, PROCESSED,
                         RESULTS_DATA, SEUIL_COURTE_PLIES, SEUILS_N, TOLERANCE)

FICHIERS = ("games", "players", "pairs")


def connexion(temp: Path | None = None, threads: int | None = None,
              memoire: str | None = None) -> duckdb.DuckDBPyConnection:
    c = duckdb.connect()
    if memoire:
        c.sql(f"SET memory_limit = '{memoire}'")
    if temp is not None:
        temp.mkdir(parents=True, exist_ok=True)
        c.sql(f"SET temp_directory = '{temp.as_posix()}'")
    if threads:
        c.sql(f"SET threads = {int(threads)}")
    c.sql("SET preserve_insertion_order = true")
    return c


def copier(c, requete: str, chemin: Path) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_suffix(".parquet.tmp")
    c.sql(f"COPY ({requete}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    os.replace(tmp, chemin)


def a_plies(c, table: str) -> bool:
    return any(r[0] == "plies" for r in c.sql(f"DESCRIBE SELECT * FROM {table}").fetchall())


def ecrire_tables(c, table: str, rep: Path) -> None:
    """Écrit games, players et pairs de la table de parties `table` dans `rep`."""
    plies = a_plies(c, table)
    courte = f"plies < {SEUIL_COURTE_PLIES}"
    copier(c, f"SELECT * FROM {table} ORDER BY t, gid", rep / "games.parquet")

    # Vue joueur-partie : une ligne par (joueur, partie), du point de vue du joueur
    col_p = "plies" if plies else "NULL::SMALLINT AS plies"
    c.sql(f"""CREATE OR REPLACE TEMP VIEW pj AS
              SELECT w AS hid, b AS adv, gid, t, res AS pts, w_elo AS elo, w_rd AS rd, tourn, {col_p} FROM {table}
              UNION ALL
              SELECT b, w, gid, t, 1 - res, b_elo, b_rd, tourn, {col_p} FROM {table}""")
    part_courtes = f", count(*) FILTER (WHERE {courte}) / count(*) AS part_courtes" if plies else ""
    copier(c, f"""
        WITH conc AS (SELECT hid, max(n_uv) AS max_n_uv FROM (SELECT hid, adv, count(*) AS n_uv FROM pj GROUP BY ALL)
                      GROUP BY hid)
        SELECT hid,
               count(*) AS n,
               sum(pts) AS points,
               count(*) FILTER (WHERE pts = 1) / count(*) AS taux_victoire,
               sum(rd)::BIGINT AS somme_rd,
               first(elo ORDER BY t, gid) AS elo_premier,
               first(elo ORDER BY t DESC, gid DESC) AS elo_dernier,
               min(t) AS t_premier,
               max(t) AS t_dernier,
               count(DISTINCT adv) AS adversaires,
               any_value(max_n_uv) / count(*) AS concentration,
               count(*) FILTER (WHERE tourn) / count(*) AS part_tournoi{part_courtes}
        FROM pj JOIN conc USING (hid)
        GROUP BY hid ORDER BY hid""", rep / "players.parquet")

    part_courtes_p = f", count(*) FILTER (WHERE {courte}) / count(*) AS part_courtes" if plies else ""
    copier(c, f"""
        WITH pg AS (SELECT least(w, b) AS u, greatest(w, b) AS v, t,
                           CASE WHEN w < b THEN res ELSE 1 - res END AS pts_u,
                           CASE WHEN w < b THEN w_rd ELSE b_rd END AS rd_u{', plies' if plies else ''}
                    FROM {table}),
             multiples AS (SELECT u, v FROM pg GROUP BY u, v HAVING count(*) > 1),
             fenetres AS (SELECT u, v, count(*) OVER (PARTITION BY u, v ORDER BY t
                                  RANGE BETWEEN CURRENT ROW AND INTERVAL 24 HOURS FOLLOWING) AS c
                          FROM pg SEMI JOIN multiples USING (u, v)),
             rafales AS (SELECT u, v, max(c) AS burst24 FROM fenetres GROUP BY u, v),
             agg AS (SELECT u, v, count(*) AS n, sum(pts_u) / count(*) AS s_u, sum(rd_u)::BIGINT AS d_u,
                            min(t) AS t_premier, max(t) AS t_dernier{part_courtes_p}
                     FROM pg GROUP BY u, v)
        SELECT u, v, n, s_u, abs(2 * s_u - 1) AS a, d_u, coalesce(burst24, 1) AS burst24,
               t_premier, t_dernier{', part_courtes' if plies else ''}
        FROM agg LEFT JOIN rafales USING (u, v)
        ORDER BY u, v""", rep / "pairs.parquet")


def dichotomie(c, cible: int, precision: float = PRECISION_DICHOTOMIE, iterations: int = 60) -> dict:
    """Plus petit intervalle [lo, hi] tel que f(q) = #{parties : max(k_w, k_b) < q} encadre la cible ;
    s'arrête dès que |f(q) / cible − 1| ≤ precision. Table `gm(m)` attendue."""
    lo, hi = 0.0, 1.0
    for i in range(1, iterations + 1):
        q = (lo + hi) / 2
        n = c.sql(f"SELECT count(*) FROM gm WHERE m < {q!r}").fetchall()[0][0]
        if abs(n / cible - 1) <= precision:
            break
        lo, hi = (q, hi) if n < cible else (lo, q)
    return {"q": q, "parties": n, "cible": cible, "ecart_relatif": n / cible - 1, "iterations": i}


def sha256(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def indicateurs(c, rep: Path) -> dict:
    """Agrégats de la tâche 5, sans aucun identifiant."""
    g, p, pr = (f"read_parquet('{(rep / f).as_posix()}.parquet')" for f in FICHIERS)
    parties = c.sql(f"SELECT count(*) FROM {g}").fetchall()[0][0]
    comptes = c.sql(f"SELECT count(*) FROM {p}").fetchall()[0][0]
    paires = c.sql(f"SELECT count(*) FROM {pr}").fetchall()[0][0]
    qs = [0.5, 0.9, 0.99, 0.999]
    quant = c.sql(f"SELECT quantile_disc(n, {qs}), max(n), sum(n) / count(*) FROM {pr}").fetchall()[0]
    out = {
        "parties": parties, "comptes": comptes, "paires": paires,
        "degre_moyen": 2 * paires / comptes,            # graphe simple : adversaires distincts par compte
        "parties_par_compte": 2 * parties / comptes,    # multigraphe
        "n_par_paire": {"quantiles": dict(zip([str(x) for x in qs], quant[0])), "max": quant[1], "moyenne": quant[2]},
        "paires_n_ge_2": c.sql(f"SELECT count(*) FROM {pr} WHERE n >= 2").fetchall()[0][0],
    }
    seuils = sorted({SEUILS_N[0], FARMING_N, SEUILS_N[1]})
    out["part_parties_paires_n_ge"] = {
        str(s): c.sql(f"SELECT sum(n) FILTER (WHERE n >= {s}) / sum(n) FROM {pr}").fetchall()[0][0] for s in seuils}
    out["paires_farming_a_ge_0_8"] = {}
    for s in seuils:
        n_p, n_c = c.sql(f"""
            WITH f AS (SELECT u, v FROM {pr} WHERE n >= {s} AND a >= {FARMING_A})
            SELECT (SELECT count(*) FROM f), (SELECT count(*) FROM (SELECT u FROM f UNION SELECT v FROM f))
        """).fetchall()[0]
        out["paires_farming_a_ge_0_8"][f"n_ge_{s}"] = {"paires": n_p, "comptes": n_c}
    out["paires_burst24_ge"] = {str(b): c.sql(f"SELECT count(*) FROM {pr} WHERE burst24 >= {b}").fetchall()[0][0]
                                for b in sorted({SEUILS_N[0], BURST_MIN, SEUILS_N[1]})}
    if a_plies(c, g):
        out["part_parties_courtes"] = c.sql(
            f"SELECT count(*) FILTER (WHERE plies < {SEUIL_COURTE_PLIES}) / count(*) FROM {g}").fetchall()[0][0]
    out["part_parties_tournoi"] = c.sql(f"SELECT count(*) FILTER (WHERE tourn) / count(*) FROM {g}").fetchall()[0][0]
    out["periode"] = [str(x) for x in c.sql(f"SELECT min(t), max(t) FROM {g}").fetchall()[0]]
    return out


def construire(chunks: str, cles: Path | None, base: Path, nom_complet: str, cibles: dict[str, int] | None,
               temp: Path | None = None, threads: int | None = None, memoire: str | None = None) -> dict:
    """Construit le mois complet puis, si `cibles`, les échantillons emboîtés. Renvoie le résumé."""
    c = connexion(temp, threads, memoire)
    t0 = time.perf_counter()
    c.sql(f"CREATE TABLE parties AS SELECT * FROM read_parquet('{chunks}', hive_partitioning = false)")
    doublons = c.sql("SELECT count(*) - count(DISTINCT gid) FROM parties").fetchall()[0][0]
    if doublons:
        raise RuntimeError(f"{doublons} gid en double")
    rep = base / nom_complet
    ecrire_tables(c, "parties", rep)
    res: dict = {"complet": {"repertoire": nom_complet, "duree_s": round(time.perf_counter() - t0, 1)}}
    if cibles:
        c.sql(f"CREATE TABLE cles AS SELECT hid, k FROM read_parquet('{cles.as_posix()}')")
        c.sql("""CREATE TABLE gm AS SELECT p.gid, greatest(kw.k, kb.k) AS m FROM parties p
                 JOIN cles kw ON kw.hid = p.w JOIN cles kb ON kb.hid = p.b""")
        manquants = c.sql("SELECT (SELECT count(*) FROM parties) - (SELECT count(*) FROM gm)").fetchall()[0][0]
        if manquants:
            raise RuntimeError(f"{manquants} parties sans clé d'échantillonnage")
        precedent = 0.0
        for nom, cible in sorted(cibles.items(), key=lambda x: x[1]):
            t1 = time.perf_counter()
            d = dichotomie(c, cible)
            if not d["q"] > precedent:
                raise RuntimeError("q non croissant : échantillons non emboîtés")
            precedent = d["q"]
            d["dans_tolerance"] = abs(d["ecart_relatif"]) <= TOLERANCE
            c.sql(f"CREATE OR REPLACE TABLE ech AS SELECT p.* FROM parties p SEMI JOIN "
                  f"(SELECT gid FROM gm WHERE m < {d['q']!r}) s USING (gid)")
            ecrire_tables(c, "ech", base / nom)
            d["duree_s"] = round(time.perf_counter() - t1, 1)
            res[nom] = d
    for nom in [nom_complet, *(sorted(cibles) if cibles else [])]:
        r = res["complet"] if nom == nom_complet else res[nom]
        r["sha256"] = {f"{f}.parquet": sha256(base / nom / f"{f}.parquet") for f in FICHIERS}
    c.close()
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--month", required=True)
    ap.add_argument("--sans-echantillons", action="store_true")
    ap.add_argument("--sortie", default=None, help="répertoire de sortie (défaut : data/processed)")
    ap.add_argument("--memoire", default="8GB", help="limite mémoire de DuckDB (au-delà, déversement sur disque)")
    a = ap.parse_args()
    base = Path(a.sortie) if a.sortie else PROCESSED
    chunks = (PROCESSED / f"month={a.month}" / "chunk_*.parquet").as_posix()
    if not list((PROCESSED / f"month={a.month}").glob("chunk_*.parquet")):
        raise SystemExit(f"aucun chunk pour {a.month} : lancer d'abord python -m data.extract --month {a.month}")
    nom_complet = f"complet_{a.month}"
    cibles = None if a.sans_echantillons else CIBLES
    t0 = time.perf_counter()
    res = construire(chunks, PRIVATE / "sampling_keys.parquet", base, nom_complet, cibles,
                     temp=PROCESSED / "_duckdb_tmp", memoire=a.memoire)
    print(f"tables construites en {time.perf_counter() - t0:.0f} s")
    if cibles:
        samples = {"mois": a.month, "cle": "k = int(SHA-256('lichess-sujet3-2026|' + pseudo minuscule)[:16], 16) / 2**64",
                   "regle": "partie gardée si k_blancs < q et k_noirs < q", "tolerance": TOLERANCE,
                   "precision_dichotomie": PRECISION_DICHOTOMIE,
                   **{n: {k: v for k, v in res[n].items()} for n in sorted(cibles)}}
        (base / "samples.json").write_text(json.dumps(samples, ensure_ascii=False, indent=1) + "\n",
                                           encoding="utf-8", newline="\n")
        for n in sorted(cibles):
            r = res[n]
            print(f"  {n} : q = {r['q']!r}, {r['parties']} parties (cible {r['cible']}, écart "
                  f"{r['ecart_relatif']:+.3%}, {r['iterations']} itérations), dans ±5 % : {r['dans_tolerance']}")

    # Indicateurs (tâche 5) : agrégats seulement, fusionnés dans results/data/data_summary.json
    c = connexion(PROCESSED / "_duckdb_tmp", memoire=a.memoire)
    chemin = RESULTS_DATA / "data_summary.json"
    resume = json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}
    resume[nom_complet] = indicateurs(c, base / nom_complet)
    if cibles:
        for n in sorted(cibles):
            resume[n] = {"q": res[n]["q"], **indicateurs(c, base / n)}
    RESULTS_DATA.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(resume, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"écrit : results/data/data_summary.json ({', '.join(resume)})")


if __name__ == "__main__":
    main()
