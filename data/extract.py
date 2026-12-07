"""Tâche 3 : extraction d'un mois (blitz, pseudonymisée), fichier par fichier, avec reprise.

    python -m data.extract --month 2025-09

Pour chaque fichier Parquet du mois sur Hugging Face :
1. lit les colonnes légères par projection (plus `movetext` si CALCUL_PLIES, réduit aussitôt au
   nombre de demi-coups) ;
2. classe chaque partie : gardée, ou exclue pour le premier motif de MOTIFS_EXCLUSION ;
3. pseudonymise (hid des joueurs, gid de la partie) et écrit
   data/processed/month=AAAA-MM/chunk_XXXXX.parquet, trié par (t, gid) ;
4. consigne les comptes dans data/processed/month=AAAA-MM/_exclusions.json, et les pseudonymes du
   fichier (hid, username, k) dans data/private/month=AAAA-MM/noms_XXXXX.parquet.

Le chunk est écrit en dernier (fichier temporaire, puis renommage) : un chunk présent est complet, et
il est sauté à la relance. On peut donc interrompre et relancer la commande sans perte.
À la fin, data/private/mapping.parquet (hid, username) et data/private/sampling_keys.parquet (hid, k)
sont reconstruits à partir de tous les fichiers noms_*.parquet.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import pyarrow as pa

from data import hf, pseudo
from data.config import (BLITZ_MAX_S, BLITZ_MIN_S, CALCUL_PLIES, COLONNES_LEGERES, MOTIFS_EXCLUSION,
                         MOTS_TOURNOI, PRIVATE, PROCESSED, SQL_BLITZ, SQL_PLIES, TITRE_BOT)

SQL_TC = r"regexp_full_match(TimeControl, '\d+\+\d+')"
SQL_DUREE = (f"CASE WHEN {SQL_TC} THEN CAST(split_part(TimeControl, '+', 1) AS INTEGER) "
             f"+ 40 * CAST(split_part(TimeControl, '+', 2) AS INTEGER) END")


def ecrire_json_atomique(chemin: Path, contenu: dict) -> None:
    tmp = chemin.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(contenu, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, chemin)


def traiter_fichier(url: str, sortie: Path, noms_sortie: Path, sel: bytes, cache: dict[str, tuple[str, float]],
                    plies: bool, threads: int) -> dict:
    """Traite un fichier et renvoie son entrée du journal des exclusions. N'écrit le chunk qu'à la fin."""
    c = hf.connexion(threads)
    t0 = time.perf_counter()
    cols = ", ".join(COLONNES_LEGERES)
    col_plies = f", {SQL_PLIES}::INTEGER AS plies" if plies else ""
    mots = "|".join(MOTS_TOURNOI)
    hf.avec_reprises(lambda: c.sql(f"""
        CREATE OR REPLACE TABLE brut AS
        SELECT {cols}{col_plies}, file_row_number AS rang,
               CASE
                 WHEN NOT coalesce({SQL_BLITZ}, false) THEN 'non_blitz'
                 WHEN coalesce(WhiteTitle = '{TITRE_BOT}', false) OR coalesce(BlackTitle = '{TITRE_BOT}', false)
                   THEN 'bot'
                 WHEN lower(White) = lower(Black) THEN 'auto_partie'
                 WHEN Result IS NULL OR Result NOT IN ('1-0', '0-1', '1/2-1/2') THEN 'resultat_inconnu'
                 WHEN WhiteElo IS NULL OR BlackElo IS NULL THEN 'elo_manquant'
               END AS motif,
               {SQL_DUREE} AS duree
        FROM read_parquet('{url}', file_row_number = true)"""))
    duree_lecture = time.perf_counter() - t0

    # Comptes par motif (lues = gardées + somme des exclusions, par construction du CASE)
    lues = c.sql("SELECT count(*) FROM brut").fetchall()[0][0]
    par_motif = dict(c.sql("SELECT coalesce(motif, 'gardees'), count(*) FROM brut GROUP BY 1").fetchall())
    entree = {"lues": lues, **{m: par_motif.get(m, 0) for m in MOTIFS_EXCLUSION},
              "gardees": par_motif.get("gardees", 0)}
    # Contrôles indépendants sur les parties gardées (doivent valoir 0)
    bot_g, auto_g, nul_g = c.sql(f"""
        SELECT count(*) FILTER (WHERE WhiteTitle = '{TITRE_BOT}' OR BlackTitle = '{TITRE_BOT}'),
               count(*) FILTER (WHERE lower(White) = lower(Black)),
               count(*) FILTER (WHERE White IS NULL OR Black IS NULL OR Site IS NULL OR UTCDate IS NULL
                                  OR UTCTime IS NULL)
        FROM brut WHERE motif IS NULL""").fetchall()[0]
    entree["controles_gardees"] = {"bot": bot_g, "auto_partie": auto_g, "champs_cles_nuls": nul_g}
    entree["gardees_sans_prefixe_rated"] = c.sql(
        "SELECT count(*) FROM brut WHERE motif IS NULL AND Event NOT LIKE 'Rated Blitz%'").fetchall()[0][0]
    # Cohérence cadence (Event) / durée estimée base + 40 × inc : comptée, rien n'est exclu
    entree["cadence"] = dict(zip(
        ["event_blitz_duree_hors_blitz", "event_blitz_duree_inconnue", "event_autre_duree_blitz",
         "gardees_duree_hors_blitz"],
        c.sql(f"""
        SELECT count(*) FILTER (WHERE coalesce({SQL_BLITZ}, false)
                                  AND (duree < {BLITZ_MIN_S} OR duree >= {BLITZ_MAX_S})),
               count(*) FILTER (WHERE coalesce({SQL_BLITZ}, false) AND duree IS NULL),
               count(*) FILTER (WHERE NOT coalesce({SQL_BLITZ}, false)
                                  AND duree >= {BLITZ_MIN_S} AND duree < {BLITZ_MAX_S}),
               count(*) FILTER (WHERE motif IS NULL AND (duree IS NULL OR duree < {BLITZ_MIN_S}
                                                           OR duree >= {BLITZ_MAX_S}))
        FROM brut""").fetchall()[0]))

    # Pseudonymes : un hachage par pseudonyme distinct (cache partagé entre les fichiers)
    noms = [r[0] for r in c.sql("""SELECT DISTINCT n FROM (SELECT lower(White) AS n FROM brut WHERE motif IS NULL
                                   UNION ALL SELECT lower(Black) FROM brut WHERE motif IS NULL) ORDER BY n""").fetchall()]
    nouveaux = 0
    for n in noms:
        if n not in cache:
            cache[n] = (pseudo.hid(n, sel), pseudo.cle(n))
            nouveaux += 1
    t_noms = pa.table({"username": noms, "hid": [cache[n][0] for n in noms], "k": [cache[n][1] for n in noms]})
    c.register("t_noms", t_noms)
    # Identifiant de partie : un HMAC par partie gardée (Site est unique par partie)
    sites = c.sql("SELECT rang, Site FROM brut WHERE motif IS NULL").arrow().read_all()
    t_gid = pa.table({"rang": sites["rang"],
                      "gid": [pseudo.gid(s, sel) for s in sites["Site"].to_pylist()]})
    c.register("t_gid", t_gid)
    entree["pseudonymes_distincts"] = len(noms)
    entree["pseudonymes_nouveaux_dans_ce_lancement"] = nouveaux

    # Écritures : pseudonymes (privé), journal, puis le chunk en dernier
    noms_sortie.parent.mkdir(parents=True, exist_ok=True)
    tmp_noms = noms_sortie.with_suffix(".parquet.tmp")
    c.sql(f"COPY (SELECT hid, username, k FROM t_noms ORDER BY hid) TO '{tmp_noms.as_posix()}' "
          f"(FORMAT parquet, COMPRESSION zstd)")
    os.replace(tmp_noms, noms_sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    tmp = sortie.with_suffix(".parquet.tmp")
    sel_plies = ", plies::SMALLINT AS plies" if plies else ""
    c.sql(f"""
        COPY (
          SELECT g.gid, nw.hid AS w, nb.hid AS b,
                 (UTCDate + UTCTime::TIME)::TIMESTAMP AS t,
                 (CASE Result WHEN '1-0' THEN 1.0 WHEN '0-1' THEN 0.0 ELSE 0.5 END)::DOUBLE AS res,
                 WhiteElo::INTEGER AS w_elo, BlackElo::INTEGER AS b_elo,
                 WhiteRatingDiff::INTEGER AS w_rd, BlackRatingDiff::INTEGER AS b_rd,
                 CAST(split_part(TimeControl, '+', 1) AS INTEGER) AS base,
                 CAST(split_part(TimeControl, '+', 2) AS INTEGER) AS inc,
                 Termination AS term,
                 regexp_matches(lower(Event), '{mots}') AS tourn{sel_plies}
          FROM brut
          JOIN t_gid g USING (rang)
          JOIN t_noms nw ON nw.username = lower(White)
          JOIN t_noms nb ON nb.username = lower(Black)
          WHERE motif IS NULL
          ORDER BY t, g.gid
        ) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)""")
    ecrites = c.sql(f"SELECT count(*) FROM read_parquet('{tmp.as_posix()}')").fetchall()[0][0]
    if ecrites != entree["gardees"]:
        raise RuntimeError(f"{ecrites} lignes écrites pour {entree['gardees']} gardées")
    entree["mesures"] = {"duree_lecture_s": round(duree_lecture, 1),
                         "duree_totale_s": round(time.perf_counter() - t0, 1),
                         "octets_chunk": tmp.stat().st_size}
    c.close()
    return entree | {"_tmp": str(tmp)}


def finaliser_prive() -> dict:
    """Reconstruit mapping.parquet et sampling_keys.parquet à partir de tous les noms_*.parquet."""
    import duckdb

    parts = sorted(PRIVATE.glob("month=*/noms_*.parquet"))
    if not parts:
        return {}
    c = duckdb.connect()
    glob = (PRIVATE / "month=*" / "noms_*.parquet").as_posix()
    c.sql(f"CREATE TABLE tous AS SELECT DISTINCT hid, username, k FROM read_parquet('{glob}')")
    n_hid, n_user, n_lignes = c.sql(
        "SELECT count(DISTINCT hid), count(DISTINCT username), count(*) FROM tous").fetchall()[0]
    if not (n_hid == n_user == n_lignes):
        raise RuntimeError(f"collision ou incohérence : {n_hid} hid, {n_user} pseudonymes, {n_lignes} lignes")
    for nom, cols in (("mapping", "hid, username"), ("sampling_keys", "hid, k")):
        tmp = PRIVATE / f"{nom}.parquet.tmp"
        c.sql(f"COPY (SELECT {cols} FROM tous ORDER BY hid) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
        os.replace(tmp, PRIVATE / f"{nom}.parquet")
    return {"comptes_distincts": n_hid, "collisions_hid": n_user - n_hid}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--month", required=True, help="AAAA-MM")
    ap.add_argument("--threads", type=int, default=hf.HF_THREADS, help="requêtes simultanées (≤ 4)")
    ap.add_argument("--max-fichiers", type=int, default=None, help="s'arrêter après N fichiers traités")
    a = ap.parse_args()
    if a.threads > 4:
        raise SystemExit("au plus 4 téléchargements simultanés vers Hugging Face")

    sel = pseudo.charger_sel()
    fichiers = hf.fichiers_du_mois(a.month)
    rep = PROCESSED / f"month={a.month}"
    rep_prive = PRIVATE / f"month={a.month}"
    rep.mkdir(parents=True, exist_ok=True)
    journal_chemin = rep / "_exclusions.json"
    journal = json.loads(journal_chemin.read_text(encoding="utf-8")) if journal_chemin.exists() else {}
    journal.setdefault("mois", a.month)
    journal.setdefault("ordre_des_motifs", MOTIFS_EXCLUSION)
    journal["demi_coups_calcules"] = CALCUL_PLIES
    journal.setdefault("fichiers", {})
    print(f"{a.month} : {len(fichiers)} fichiers ; demi-coups : {CALCUL_PLIES} ; threads : {a.threads}", flush=True)

    cache: dict[str, tuple[str, float]] = {}
    traites, t_debut = 0, time.perf_counter()
    for i, (url, taille) in enumerate(fichiers):
        nom = url.rsplit("/", 1)[-1]
        chunk = rep / f"chunk_{i:05d}.parquet"
        if chunk.exists() and nom in journal["fichiers"]:
            continue
        if a.max_fichiers is not None and traites >= a.max_fichiers:
            break
        entree = hf.avec_reprises(lambda: traiter_fichier(url, chunk, rep_prive / f"noms_{i:05d}.parquet", sel,
                                                          cache, CALCUL_PLIES, a.threads))
        tmp = Path(entree.pop("_tmp"))
        entree = {"chunk": chunk.name, "octets_fichier_hf": taille} | entree
        journal["fichiers"][nom] = entree
        ecrire_json_atomique(journal_chemin, journal)   # le journal d'abord…
        os.replace(tmp, chunk)                          # … puis le chunk, qui marque le fichier comme fait
        traites += 1
        ecoule = time.perf_counter() - t_debut
        faits = sum(1 for j in range(len(fichiers)) if (rep / f"chunk_{j:05d}.parquet").exists())
        print(f"  [{faits}/{len(fichiers)}] {nom} : {entree['lues']} lues, {entree['gardees']} gardées, "
              f"{entree['mesures']['duree_totale_s']} s (lancement : {traites} fichiers en {ecoule / 60:.1f} min)",
              flush=True)

    faits = [j for j in range(len(fichiers)) if (rep / f"chunk_{j:05d}.parquet").exists()]
    if len(faits) == len(fichiers):
        tot = {k: sum(e[k] for e in journal["fichiers"].values()) for k in ["lues", *MOTIFS_EXCLUSION, "gardees"]}
        tot["cadence"] = {k: sum(e["cadence"][k] for e in journal["fichiers"].values())
                          for k in next(iter(journal["fichiers"].values()))["cadence"]}
        tot["egalite_verifiee_par_fichier"] = all(
            e["lues"] == e["gardees"] + sum(e[m] for m in MOTIFS_EXCLUSION) for e in journal["fichiers"].values())
        journal["totaux"] = tot
        ecrire_json_atomique(journal_chemin, journal)
        prive = finaliser_prive()
        print(f"Terminé : {tot['lues']} lues, {tot['gardees']} gardées ; égalité par fichier : "
              f"{tot['egalite_verifiee_par_fichier']} ; comptes distincts (tous mois) : "
              f"{prive.get('comptes_distincts')} ; collisions de hid : {prive.get('collisions_hid')}")
    else:
        print(f"Incomplet : {len(faits)}/{len(fichiers)} fichiers ; relancer la même commande pour reprendre.")


if __name__ == "__main__":
    main()
