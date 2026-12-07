"""Import d'un échantillon dans son store Neo4j (L3), sur le modèle du projet antérieur.

    python neo4j/import.py --store g1          # G1 dans le volume lichess_g1_data ; idem g2, g3
    powershell -File neo4j/import.ps1 -Store g1

Étapes, chronométrées :
1. export CSV (neo4j/export.py), sauté si le manifeste correspond déjà à games.parquet et plies.parquet ;
2. arrêt du serveur s'il tourne (neo4j-admin exige un serveur arrêté) ;
3. `neo4j-admin database import full` dans un conteneur éphémère (`docker compose run --rm`) qui monte
   le volume du store et data/neo4j_import en lecture seule ;
4. démarrage du serveur, attente de Bolt et de GDS ;
5. 01_constraints.cypher, 02_indexes.cypher, puis 03_pairs.cypher (relations PAIR) ;
6. contrôles (neo4j/checks.py) et taille du store.
Résumé : results/neo4j/import_<store>.json (durées, effectifs, tailles, versions ; aucun identifiant).
Le journal de neo4j-admin va dans data/neo4j_import/<G>/_admin_import.log (hors Git).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commun import (DOSSIER, ECHANTILLON_DU_STORE, IMPORT, NOM_TEST, RESULTATS, attendre, compose,  # noqa: E402
                    conteneur_en_marche, driver, executer, source_test, store_actif, taille_store)
from export import exporter, sha256  # noqa: E402
from checks import controler  # noqa: E402

PROCESSED = Path(__file__).resolve().parents[1] / "data" / "processed"


def importer(store: str, paires: bool = True, source: Path | None = None) -> dict:
    """Importe l'échantillon du store, ou, pour le store test, le graphe injecté `source` (data/injected/…)."""
    if (store == NOM_TEST) != (source is not None):
        raise SystemExit("--source est obligatoire pour le store test, et réservé à lui")
    g = NOM_TEST if source is not None else ECHANTILLON_DU_STORE[store]
    base, ech = (source.parent, source.name) if source is not None else (PROCESSED, g)
    etapes: dict = {}
    res: dict = {"store": store, "echantillon": g, "debut_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}

    # 1. Export
    man = IMPORT / g / "_manifest.json"
    t0 = time.perf_counter()
    m = json.loads(man.read_text(encoding="utf-8")) if man.exists() else {}
    pl = base / ech / "plies.parquet"
    if (m.get("sha256_source") == sha256(base / ech / "games.parquet")
            and pl.exists() and m.get("sha256_plies") == sha256(pl)):
        etapes["export"] = "cache"
    else:
        exporter(ech, base=base, nom_sortie=g)
        etapes["export"] = round(time.perf_counter() - t0, 1)
    res["manifeste_export"] = json.loads(man.read_text(encoding="utf-8"))

    # 2. Arrêt du serveur en marche
    actif = store_actif()
    if actif and conteneur_en_marche():
        compose(actif, "stop")

    # 3. neo4j-admin import
    t0 = time.perf_counter()
    journal = IMPORT / g / "_admin_import.log"
    try:
        r = compose(store, "run", "--rm", "--no-deps", "neo4j",
                    "neo4j-admin", "database", "import", "full", "--overwrite-destination=true",
                    f"--nodes=Player=/import/{g}/players.csv", f"--relationships=/import/{g}/played.csv",
                    f"--report-file=/logs/import_{g}.report", "--verbose", "neo4j", capture=True)
        journal.write_text(r.stdout + "\n" + r.stderr, encoding="utf-8")
    except subprocess.CalledProcessError as e:
        journal.write_text((e.stdout or "") + "\n" + (e.stderr or ""), encoding="utf-8")
        raise SystemExit(f"neo4j-admin import a échoué : voir {journal}")
    etapes["neo4j_admin_import"] = round(time.perf_counter() - t0, 1)

    # 4. Démarrage
    t0 = time.perf_counter()
    compose(store, "up", "-d")
    attendre()
    etapes["demarrage"] = round(time.perf_counter() - t0, 1)

    # 5. Contraintes, index, paires
    with driver() as d, d.session() as s:
        t0 = time.perf_counter()
        etapes["contraintes"] = executer(s, DOSSIER / "01_constraints.cypher")
        etapes["index"] = executer(s, DOSSIER / "02_indexes.cypher")
        etapes["contraintes_et_index_s"] = round(time.perf_counter() - t0, 1)
        if paires:
            t0 = time.perf_counter()
            etapes["paires"] = executer(s, DOSSIER / "03_pairs.cypher")
            etapes["paires_s"] = round(time.perf_counter() - t0, 1)

    # 6. Contrôles et taille
    t0 = time.perf_counter()
    res["controles"] = controler(store, source)
    etapes["controles_s"] = round(time.perf_counter() - t0, 1)
    res["taille_store_octets"] = taille_store()
    res["etapes"] = etapes
    res["fin_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--store", required=True, choices=sorted(ECHANTILLON_DU_STORE) + [NOM_TEST])
    ap.add_argument("--sans-paires", action="store_true", help="ne pas construire les relations PAIR")
    ap.add_argument("--source", default=None, help="store test seulement : dossier d'un graphe de data/injected/")
    a = ap.parse_args()
    res = importer(a.store, paires=not a.sans_paires, source=source_test(a.source) if a.source else None)
    RESULTATS.mkdir(parents=True, exist_ok=True)
    (RESULTATS / f"import_{a.store}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n",
                                                      encoding="utf-8", newline="\n")
    e = res["etapes"]
    print(f"{a.store} : import {e['neo4j_admin_import']} s, démarrage {e['demarrage']} s, "
          f"contraintes et index {e['contraintes_et_index_s']} s, PAIR {e.get('paires_s')} s ; "
          f"effectifs {res['controles']['effectifs']} ; taille {res['taille_store_octets']} ; "
          f"contrôles {'OK' if res['controles']['tout_ok'] else 'KO'}")
    return 0 if res["controles"]["tout_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
