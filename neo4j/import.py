"""Import des données prétraitées dans un store Neo4j (L3).
Utilisation :
    python neo4j/import.py --store g1
    python neo4j/import.py --store test
    powershell -File neo4j/import.ps1 -Store g1
Données sources :
    data/preprocessed/players.parquet
    data/preprocessed/games.parquet
    data/preprocessed/pairs.parquet
Fichiers d'import :
    data/neo4j_import/players.csv
    data/neo4j_import/played.csv
    data/neo4j_import/_manifest.json
Étapes, chronométrées :
  1. Export CSV, sauté si le manifeste correspond déjà au Parquet source ;
  2. arrêt du serveur s'il tourne (neo4j-admin exige une base arrêtée) ;
  3. neo4j-admin database import full dans un conteneur éphémère ;
  4. démarrage du serveur, attente de Bolt et de GDS ;
  5. création des contraintes, index et relations PAIR ;
  6. contrôles et mesure de la taille du store.
Résumé :
    results/neo4j/import_<store>.json
Journal neo4j-admin :
    data/neo4j_import/_admin_import.log (hors Git).
"""

from __future__ import annotations
import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# Permet les imports des modules du dossier neo4j/.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from commun import (  # noqa: E402
    DOSSIER,
    ECHANTILLON_DU_STORE,
    IMPORT,
    RESULTATS,
    attendre,
    compose,
    conteneur_en_marche,
    driver,
    executer,
    store_actif,
    taille_store,
)
from export import exporter, sha256  # noqa: E402
from checks import controler  # noqa: E402

RACINE = Path(__file__).resolve().parents[1]
PROCESSED = RACINE / "data" / "preprocessed"
SOURCE = PROCESSED / "games.parquet"
MANIFESTE = IMPORT / "_manifest.json"
JOURNAL = IMPORT / "_admin_import.log"

def importer(store: str, paires: bool = True) -> dict:
    """Exporte les données puis reconstruit le store Neo4j demandé."""
    if store not in ECHANTILLON_DU_STORE:
        raise SystemExit(
            f"Store inconnu : {store} "
            f"(attendu : {', '.join(sorted(ECHANTILLON_DU_STORE))})"
        )
    if not SOURCE.exists():
        raise SystemExit(f"Fichier source introuvable : {SOURCE}")
    IMPORT.mkdir(parents=True, exist_ok=True)
    etapes: dict = {}
    res: dict = {
        "store": store,
        "debut_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    # Export CSV : utilisation du cache si le manifeste correspond.
    t0 = time.perf_counter()
    cache_valide = False
    if MANIFESTE.exists():
        try:
            manifeste_existant = json.loads(
                MANIFESTE.read_text(encoding="utf-8")
            )
            cache_valide = (
                manifeste_existant.get("sha256_source") == sha256(SOURCE)
                and (IMPORT / "players.csv").exists()
                and (IMPORT / "played.csv").exists()
            )
        except (OSError, json.JSONDecodeError):
            cache_valide = False

    if cache_valide:
        etapes["export"] = "cache"
    else:
        exporter()
        etapes["export"] = round(time.perf_counter() - t0, 1)

    if not MANIFESTE.exists():
        raise SystemExit(
            f"Manifeste absent après export : {MANIFESTE}"
        )
    res["manifeste_export"] = json.loads(
        MANIFESTE.read_text(encoding="utf-8")
    )
    #arrêt du serveur Neo4j si nécessaire.
    actif = store_actif()
    if actif and conteneur_en_marche():
        print(f"[neo4j] Arrêt du store actif : {actif}")
        compose(actif, "stop")

    # import complet avec neo4j-admin.
    t0 = time.perf_counter()
    try:
        r = compose(
            store,
            "run",
            "--rm",
            "--no-deps",
            "neo4j",
            "neo4j-admin",
            "database",
            "import",
            "full",
            "--overwrite-destination=true",
            "--nodes=Player=/import/players.csv",
            "--relationships=/import/played.csv",
            "--report-file=/logs/import.report",
            "--verbose",
            "neo4j",
            capture=True,
        )
        JOURNAL.write_text(
            (r.stdout or "") + "\n" + (r.stderr or ""),
            encoding="utf-8",
        )
    except subprocess.CalledProcessError as e:
        JOURNAL.write_text(
            (e.stdout or "") + "\n" + (e.stderr or ""),
            encoding="utf-8",
        )
        raise SystemExit(
            f"neo4j-admin import a échoué : voir {JOURNAL}"
        )
    etapes["neo4j_admin_import"] = round(
        time.perf_counter() - t0, 1
    )

    # redémarrage et attente de Neo4j et GDS.
    t0 = time.perf_counter()
    compose(store, "up", "-d")
    attendre()
    etapes["demarrage"] = round(
        time.perf_counter() - t0, 1
    )

    # xontraintes, index et construction des relations PAIR.
    with driver() as d, d.session() as s:
        t0 = time.perf_counter()
        etapes["contraintes"] = executer(
            s,
            DOSSIER / "01_constraints.cypher",
        )
        etapes["index"] = executer(
            s,
            DOSSIER / "02_indexes.cypher",
        )
        etapes["contraintes_et_index_s"] = round(
            time.perf_counter() - t0, 1
        )
        if paires:
            t0 = time.perf_counter()
            etapes["paires"] = executer(
                s,
                DOSSIER / "03_pairs.cypher",
            )
            etapes["paires_s"] = round(
                time.perf_counter() - t0, 1
            )

    # contrôles et taille du store.
    t0 = time.perf_counter()
    res["controles"] = controler(store)
    etapes["controles_s"] = round(
        time.perf_counter() - t0, 1
    )
    res["taille_store_octets"] = taille_store()
    res["etapes"] = etapes
    res["fin_utc"] = datetime.now(
        timezone.utc
    ).isoformat(timespec="seconds")
    return res

def main() -> int:
    """Point d'entrée de la commande."""
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0]
    )
    ap.add_argument(
        "--store",
        required=True,
        choices=sorted(ECHANTILLON_DU_STORE),
        help="Store Neo4j à reconstruire : g1 ou test",
    )
    ap.add_argument(
        "--sans-paires",
        action="store_true",
        help="Ne pas construire les relations PAIR",
    )
    a = ap.parse_args()
    res = importer(
        a.store,
        paires=not a.sans_paires,
    )
    RESULTATS.mkdir(
        parents=True,
        exist_ok=True,
    )
    sortie = RESULTATS / f"import_{a.store}.json"
    sortie.write_text(
        json.dumps(
            res,
            ensure_ascii=False,
            indent=1,
        ) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    e = res["etapes"]
    print(
        f"{a.store} : "
        f"import {e['neo4j_admin_import']} s, "
        f"démarrage {e['demarrage']} s, "
        f"contraintes et index {e['contraintes_et_index_s']} s, "
        f"PAIR {e.get('paires_s')} s ; "
        f"effectifs {res['controles']['effectifs']} ; "
        f"taille {res['taille_store_octets']} ; "
        f"contrôles {'OK' if res['controles']['tout_ok'] else 'KO'}"
    )
    return 0 if res["controles"]["tout_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
