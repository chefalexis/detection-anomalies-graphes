"""Contrôles d'un store Neo4j (L3) : effectifs égaux aux tables Parquet, aucune propriété d'étiquette ni de
vérité terrain, montages du conteneur, versions de Neo4j, GDS et APOC.

    python neo4j/checks.py --store g1

Écrit results/neo4j/checks_<store>.json (agrégats seulement). Code de sortie 1 si un contrôle échoue.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commun import (CLES_AUTORISEES, CLES_INTERDITES, DOSSIER, ECHANTILLON_DU_STORE, NOM_TEST, RACINE,  # noqa: E402
                    RESULTATS, driver, lire, montages, source_test, store_actif)

import duckdb  # noqa: E402


def attendus(echantillon: str) -> dict:
    base = RACINE / "data" / "processed" / echantillon
    c = duckdb.connect()
    n = {f: c.sql(f"SELECT count(*) FROM read_parquet('{(base / f).as_posix()}.parquet')").fetchall()[0][0]
         for f in ("players", "games", "pairs")}
    c.close()
    return n


def attendus_source(source: Path) -> dict:
    """Effectifs attendus d'un graphe injecté : comptes, parties et paires calculés depuis games.parquet."""
    g = (source / "games.parquet").as_posix()
    c = duckdb.connect()
    p, n, pr = c.sql(f"""SELECT (SELECT count(*) FROM (SELECT w FROM read_parquet('{g}') UNION SELECT b FROM read_parquet('{g}'))),
                                 (SELECT count(*) FROM read_parquet('{g}')),
                                 (SELECT count(*) FROM (SELECT DISTINCT least(w, b), greatest(w, b) FROM read_parquet('{g}')))
                       """).fetchall()[0]
    c.close()
    return {"players": p, "games": n, "pairs": pr}


def controler(store: str, source: Path | None = None) -> dict:
    if (store == NOM_TEST) != (source is not None):
        raise SystemExit("--source est obligatoire pour le store test, et réservé à lui")
    echantillon = NOM_TEST if source is not None else ECHANTILLON_DU_STORE[store]
    if store_actif() != store:
        raise SystemExit(f"le conteneur ne sert pas le store {store} (store actif : {store_actif()})")
    with driver() as d, d.session() as s:
        r = lire(s, DOSSIER / "04_checks.cypher")
    att = attendus_source(source) if source is not None else attendus(echantillon)
    res: dict = {"store": store, "echantillon": echantillon, "controles": {}}
    ok = res["controles"]

    def verifier(nom: str, condition: bool, detail) -> None:
        ok[nom] = {"ok": bool(condition), "detail": detail}

    verifier("noeuds_player = players.parquet", r["noeuds_player"][0]["n"] == att["players"],
             {"neo4j": r["noeuds_player"][0]["n"], "parquet": att["players"]})
    verifier("relations_played = games.parquet", r["relations_played"][0]["n"] == att["games"],
             {"neo4j": r["relations_played"][0]["n"], "parquet": att["games"]})
    verifier("aucune relation PLAYED sans plies", r["played_sans_plies"][0]["n"] == 0, r["played_sans_plies"][0]["n"])
    verifier("relations_pair = pairs.parquet", r["relations_pair"][0]["n"] == att["pairs"],
             {"neo4j": r["relations_pair"][0]["n"], "parquet": att["pairs"]})
    verifier("pair orientées u.hid < v.hid", r["pair_mal_orientees"][0]["n"] == 0, r["pair_mal_orientees"][0]["n"])
    etiquettes = sorted(r["etiquettes"][0]["valeurs"])
    types = sorted(r["types"][0]["valeurs"])
    verifier("étiquettes = {Player}", etiquettes == ["Player"], etiquettes)
    verifier("types ⊆ {PLAYED, PAIR}", set(types) <= {"PLAYED", "PAIR"}, types)
    cles = {x["entite"]: sorted(x["cles"]) for x in r["cles_noeuds"] + r["cles_relations"]}
    hors = {e: sorted(set(k) - CLES_AUTORISEES.get(e, set())) for e, k in cles.items()}
    verifier("clés des nœuds et relations ⊆ schéma autorisé", not any(hors.values()), {"cles": cles, "hors_schema": hors})
    existantes = set(r["cles_existantes"][0]["valeurs"])
    verifier("aucune clé d'étiquette ni de vérité terrain dans la base", not (existantes & CLES_INTERDITES),
             sorted(existantes & CLES_INTERDITES))
    m = [{"source": x.get("Source") or x.get("Name"), "destination": x.get("Destination"), "ecriture": x.get("RW")}
         for x in montages()]
    liaisons = [x for x in m if x["destination"] not in ("/data", "/logs")]
    attendu_import = {"destination": "/import", "ecriture": False}
    imp = [x for x in liaisons if x["destination"] == "/import"]
    verifier("montages : /import = data/neo4j_import en lecture seule, /plugins, rien d'autre",
             len(imp) == 1 and imp[0]["ecriture"] is False and imp[0]["source"].replace("\\", "/").endswith(
                 "data/neo4j_import") and {x["destination"] for x in liaisons} <= {"/import", "/plugins"},
             {"montages": [{"destination": x["destination"], "ecriture": x["ecriture"],
                            "source": Path(x["source"]).name if x["source"] else None} for x in m],
              "attendu": attendu_import})
    res["versions"] = {x["name"]: {"version": x["version"], "edition": x["edition"]} for x in r["versions"]}
    res["versions"].update({"gds": r["plugins"][0]["gds"], "apoc": r["plugins"][0]["apoc"]})
    res["effectifs"] = {"Player": r["noeuds_player"][0]["n"], "PLAYED": r["relations_played"][0]["n"],
                        "PAIR": r["relations_pair"][0]["n"]}
    res["tout_ok"] = all(v["ok"] for v in ok.values())
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--store", default="g1", choices=sorted(ECHANTILLON_DU_STORE) + [NOM_TEST])
    ap.add_argument("--source", default=None, help="store test seulement : dossier d'un graphe de data/injected/")
    a = ap.parse_args()
    res = controler(a.store, source_test(a.source) if a.source else None)
    RESULTATS.mkdir(parents=True, exist_ok=True)
    (RESULTATS / f"checks_{a.store}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n",
                                                      encoding="utf-8", newline="\n")
    for nom, v in res["controles"].items():
        print(f"  {'OK ' if v['ok'] else 'KO '} {nom}")
    print(f"versions : {res['versions']}")
    return 0 if res["tout_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
