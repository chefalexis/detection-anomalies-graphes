"""Passe `movetext` (écart E3, décision du concepteur en L0) : nombre de demi-coups de chaque partie gardée.

    python -m data.plies --month 2025-09           # avec reprise : un fichier déjà écrit est sauté
    python -m data.plies --month 2025-09 --couverture
    powershell -File scripts/plies_bg.ps1          # même passe, dans un processus détaché

Pour chaque fichier Hugging Face du mois, on lit seulement `Site` et `movetext`. On compte les
demi-coups dans DuckDB (expression SQL_PLIES ci-dessous) et on calcule `gid` exactement comme L1
(data.pseudo.gid, même sel). On garde les seules parties du chunk L1 correspondant.
Sortie : data/processed/month=AAAA-MM/plies/chunk_XXXXX.parquet (gid, plies), hors Git, plus un
journal _journal.json. Les chunks de L1, les échantillons et leurs empreintes ne changent pas.

Comptage des demi-coups. On retire, dans cet ordre :
1. les commentaires `{…}` et les commentaires de fin de ligne `;…` ;
2. les variantes `(…)`, sur 3 niveaux d'imbrication ;
3. les annotations `$n` ;
4. les numéros de coups (`12.` et `12...`).
On compte ensuite les jetons qui commencent par une lettre de coup SAN : a-h, K, Q, R, B, N ou O (roque).
Le résultat final (`1-0`, `0-1`, `1/2-1/2`, `*`) commence par un chiffre ou par `*` : il n'est pas compté.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from data.config import MOIS, PROCESSED

# --- Comptage -----------------------------------------------------------------------------------
NIVEAUX_VARIANTES = 3
_ETAPES = [
    (r"\{[^}]*\}", " "),          # commentaires {…}
    (r";[^\n]*", " "),            # commentaires de fin de ligne
    *[(r"\([^()]*\)", " ")] * NIVEAUX_VARIANTES,   # variantes, de l'intérieur vers l'extérieur
    (r"\$[0-9]+", " "),           # annotations $n
    (r"[0-9]+\.+", " "),          # numéros de coups : « 12. » et « 12... »
]
_JETON = r"(^|\s)[a-hKQRBNO]"


def compter_plies(movetext: str | None) -> int | None:
    """Référence Python : nombre de demi-coups d'un movetext PGN."""
    if movetext is None:
        return None
    x = movetext
    for motif, remplacement in _ETAPES:
        x = re.sub(motif, remplacement, x)
    return len(re.findall(_JETON, x))


def sql_plies(colonne: str = "movetext") -> str:
    """Même calcul en SQL DuckDB (moteur RE2, mêmes expressions)."""
    x = colonne
    for motif, remplacement in _ETAPES:
        x = f"regexp_replace({x}, '{motif}', '{remplacement}', 'g')"
    return f"len(regexp_extract_all({x}, '{_JETON}'))"


# --- Passe sur le mois ------------------------------------------------------------------------------

def rep_plies(mois: str = MOIS) -> Path:
    return PROCESSED / f"month={mois}" / "plies"


def passe(mois: str = MOIS) -> None:
    import duckdb

    from data import pseudo
    from data.hf import avec_reprises, connexion, fichiers_du_mois
    from data.label import prendre_verrou

    rep = rep_plies(mois)
    rep.mkdir(parents=True, exist_ok=True)
    verrou = rep / ".lock"
    prendre_verrou(verrou)
    try:
        sel = pseudo.charger_sel()
        exclusions = json.loads((PROCESSED / f"month={mois}" / "_exclusions.json").read_text(encoding="utf-8"))
        jpath = rep / "_journal.json"
        journal = json.loads(jpath.read_text(encoding="utf-8")) if jpath.exists() else {}
        fichiers = fichiers_du_mois(mois)
        t0 = time.perf_counter()
        faits = 0
        for i, (url, _) in enumerate(fichiers):
            nom = url.rsplit("/", 1)[-1]
            chunk = exclusions["fichiers"][nom]["chunk"]
            sortie = rep / chunk
            if sortie.exists() and nom in journal:
                continue
            t1 = time.perf_counter()

            def lire():
                c = connexion()
                c.sql("SET memory_limit = '4GB'")
                try:
                    return c.sql(f"SELECT Site, {sql_plies()}::INTEGER AS plies FROM read_parquet('{url}')"
                                 ).arrow().read_all()
                finally:
                    c.close()

            t = avec_reprises(lire)
            duree_lecture = time.perf_counter() - t1
            lus = pa.table({"gid": [pseudo.gid(s, sel) for s in t["Site"].to_pylist()], "plies": t["plies"]})
            del t
            c = duckdb.connect()
            c.register("lus", lus)
            chemin_chunk = (PROCESSED / f"month={mois}" / chunk).as_posix()
            gardees = c.sql(f"SELECT count(*) FROM read_parquet('{chemin_chunk}')").fetchall()[0][0]
            res = c.sql(f"""SELECT l.gid, l.plies::SMALLINT AS plies FROM lus l
                            SEMI JOIN read_parquet('{chemin_chunk}') g USING (gid) ORDER BY l.gid""").arrow().read_all()
            c.close()
            if res.num_rows != gardees or len(set(res["gid"].to_pylist())) != gardees:
                raise RuntimeError(f"{nom} : {res.num_rows} parties retrouvées pour {gardees} gardées")
            tmp = sortie.with_suffix(".parquet.tmp")
            pq.write_table(res, tmp, compression="zstd")
            os.replace(tmp, sortie)
            p = res["plies"].to_pylist()
            journal[nom] = {"index": i, "chunk": chunk, "lues": lus.num_rows, "gardees": gardees,
                            "plies_nuls": sum(1 for x in p if x is None), "plies_min": min(p), "plies_max": max(p),
                            "duree_lecture_s": round(duree_lecture, 1),
                            "duree_totale_s": round(time.perf_counter() - t1, 1)}
            tmpj = jpath.with_suffix(".json.tmp")
            tmpj.write_text(json.dumps(journal, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
            os.replace(tmpj, jpath)
            faits += 1
            print(f"  {len(journal)}/{len(fichiers)} {nom} : {gardees} parties en {journal[nom]['duree_totale_s']} s "
                  f"(ce lancement : {faits} fichiers, {time.perf_counter() - t0:.0f} s)", flush=True)
        print(f"plies : {len(journal)}/{len(fichiers)} fichiers", flush=True)
    finally:
        verrou.unlink(missing_ok=True)


def couverture(mois: str = MOIS) -> dict:
    """Chaque gid du mois a-t-il un plies ? Quantiles de la distribution. Agrégats seulement."""
    import duckdb

    c = duckdb.connect()
    g = (PROCESSED / f"complet_{mois}" / "games.parquet").as_posix()
    p = (rep_plies(mois) / "chunk_*.parquet").as_posix()
    total, couverts, nuls, doublons = c.sql(f"""
        WITH p AS (SELECT * FROM read_parquet('{p}'))
        SELECT (SELECT count(*) FROM read_parquet('{g}')),
               (SELECT count(*) FROM read_parquet('{g}') SEMI JOIN p USING (gid)),
               (SELECT count(*) FROM p WHERE plies IS NULL),
               (SELECT count(*) - count(DISTINCT gid) FROM p)""").fetchall()[0]
    qs = [0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99]
    q, mn, mx, moy, court = c.sql(f"""SELECT quantile_disc(plies, {qs}), min(plies), max(plies), avg(plies),
                                             count(*) FILTER (WHERE plies < 20) / count(*)
                                      FROM read_parquet('{p}')""").fetchall()[0]
    c.close()
    return {"mois": mois, "parties_du_mois": total, "parties_avec_plies": couverts, "couverture": couverts / total,
            "plies_nuls": nuls, "gid_en_double": doublons,
            "quantiles": dict(zip([str(x) for x in qs], q)), "min": mn, "max": mx, "moyenne": moy,
            "part_plies_lt_20": court}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--month", default=MOIS)
    ap.add_argument("--couverture", action="store_true", help="contrôle de couverture (après la passe)")
    a = ap.parse_args()
    if a.couverture:
        res = couverture(a.month)
        chemin = rep_plies(a.month) / "_couverture.json"
        chemin.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps(res, ensure_ascii=False))
        return
    passe(a.month)


if __name__ == "__main__":
    main()
