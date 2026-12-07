"""Outils communs aux scripts de neo4j/ : .env, docker compose, driver, fichiers Cypher, tailles.

Ce dossier n'a volontairement pas de __init__.py : le paquet Python `neo4j` (driver) doit rester
celui de l'environnement virtuel. Les scripts se lancent comme fichiers (python neo4j/import.py) et
les tests chargent ce module par son chemin.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

DOSSIER = RACINE / "neo4j"
IMPORT = RACINE / "data" / "neo4j_import"
RESULTATS = RACINE / "results" / "neo4j"
CONTENEUR = "lichess-neo4j"
BOLT = "bolt://localhost:7687"
STORES = ("g1", "g2", "g3", "test")
ECHANTILLON_DU_STORE = {"g1": "G1", "g2": "G2", "g3": "G3"}
# Store « test » : un graphe injecté (L4), passé par --source. Seuls les dossiers de data/injected/ sont
# acceptés (liste blanche) : jamais la vérité terrain, les étiquettes ni les pseudonymes.
SOURCES_AUTORISEES = RACINE / "data" / "injected"
NOM_TEST = "test"


def source_test(source) -> Path:
    s = Path(source).resolve()
    if not s.is_relative_to(SOURCES_AUTORISEES.resolve()):
        raise SystemExit(f"--source refusé : seuls les dossiers de data/injected/ sont acceptés ({source})")
    if not ((s / "games.parquet").exists() and (s / "plies.parquet").exists()):
        raise SystemExit(f"--source : games.parquet ou plies.parquet absent dans {source}")
    return s

# Schéma attendu : toute autre clé, étiquette ou type est une fuite (étiquettes, vérité terrain…).
CLES_AUTORISEES = {
    "Player": {"hid", "n_games", "elo_med"},
    "PLAYED": {"gid", "t", "res", "w_elo", "b_elo", "w_rd", "b_rd", "rd_absent", "base", "inc", "term", "tourn",
               "plies"},
    "PAIR": {"n", "s_u", "a", "d_u", "burst24", "E", "z"},
}
CLES_INTERDITES = {"classe", "marque", "ferme", "absent", "sain", "tosViolation", "disabled", "createdAt", "title",
                   "blitz_games", "label", "labels", "truth", "injected", "injecte", "beneficiaire", "nourricier",
                   "role", "username", "pseudo", "Site", "White", "Black"}


def env() -> dict:
    from dotenv import dotenv_values

    v = {k: x for k, x in dotenv_values(RACINE / ".env").items() if x is not None}
    if not v.get("NEO4J_PASSWORD"):
        raise SystemExit("NEO4J_PASSWORD absent de .env (voir .env.example)")
    return v


def compose(store: str, *args: str, capture: bool = False) -> subprocess.CompletedProcess:
    """docker compose avec NEO4J_STORE ; le mot de passe passe par l'environnement, jamais affiché."""
    if store not in STORES:
        raise SystemExit(f"store inconnu : {store} (attendu : {', '.join(STORES)})")
    e = {**os.environ, **{k: v for k, v in env().items() if k.startswith("NEO4J_")}, "NEO4J_STORE": store}
    print(f"[neo4j] docker compose {' '.join(args)}  (NEO4J_STORE={store})", flush=True)
    return subprocess.run(["docker", "compose", *args], cwd=RACINE, env=e, check=True, text=True,
                          encoding="utf-8", errors="replace", capture_output=capture)


def store_actif() -> str | None:
    """Store monté par le conteneur, s'il existe (même arrêté)."""
    r = subprocess.run(["docker", "inspect", CONTENEUR, "--format", "{{json .Mounts}}"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        return None
    for m in json.loads(r.stdout or "[]"):
        nom = m.get("Name") or ""
        if m.get("Destination") == "/data" and nom.startswith("lichess_"):
            return nom[len("lichess_"):-len("_data")]
    return None


def conteneur_en_marche() -> bool:
    r = subprocess.run(["docker", "inspect", CONTENEUR, "--format", "{{.State.Running}}"],
                       capture_output=True, text=True)
    return r.returncode == 0 and r.stdout.strip() == "true"


def montages() -> list[dict]:
    r = subprocess.run(["docker", "inspect", CONTENEUR, "--format", "{{json .Mounts}}"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return json.loads(r.stdout or "[]") if r.returncode == 0 else []


def driver():
    from neo4j import GraphDatabase

    return GraphDatabase.driver(BOLT, auth=("neo4j", env()["NEO4J_PASSWORD"]))


def attendre(timeout: float = 600) -> float:
    """Attend que Bolt réponde ET que GDS soit chargé."""
    t0 = time.perf_counter()
    dernier = None
    while time.perf_counter() - t0 < timeout:
        try:
            with driver() as d, d.session() as s:
                s.run("RETURN gds.version() AS v").single()
            return time.perf_counter() - t0
        except Exception as e:  # noqa: BLE001 — serveur pas encore prêt
            dernier = e
            time.sleep(3)
    raise SystemExit(f"Neo4j non prêt après {timeout:.0f} s : {type(dernier).__name__}")


def instructions(chemin: Path) -> list[tuple[str, str]]:
    """Découpe un fichier Cypher en (nom, texte). Un bloc commence par « // @nom » ; les instructions
    sont séparées par « ; » en fin de ligne. Les lignes « // » ordinaires sont des commentaires."""
    out, nom, tampon = [], None, []
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*//\s*@(\S+)", ligne)
        if m:
            nom = m.group(1)
            continue
        if re.match(r"\s*//", ligne) or not ligne.strip():
            continue
        tampon.append(ligne)
        if ligne.rstrip().endswith(";"):
            texte = "\n".join(tampon).rstrip().rstrip(";")
            out.append((nom or f"instruction_{len(out) + 1}", texte))
            nom, tampon = None, []
    if "".join(tampon).strip():
        out.append((nom or f"instruction_{len(out) + 1}", "\n".join(tampon)))
    return out


def executer(session, chemin: Path, params: dict | None = None) -> dict:
    """Exécute chaque instruction en transaction implicite (CALL … IN TRANSACTIONS) ; temps et compteurs."""
    out = {}
    for nom, texte in instructions(chemin):
        t0 = time.perf_counter()
        c = session.run(texte, params or {}).consume().counters
        out[nom] = {"secondes": round(time.perf_counter() - t0, 2), "noeuds_crees": c.nodes_created,
                    "relations_creees": c.relationships_created, "proprietes": c.properties_set,
                    "contraintes": c.constraints_added, "index": c.indexes_added}
    return out


def lire(session, chemin: Path, params: dict | None = None) -> dict:
    """Exécute des requêtes de lecture nommées ; renvoie {nom: liste de lignes (dict)}."""
    return {nom: [dict(r) for r in session.run(texte, params or {})] for nom, texte in instructions(chemin)}


def taille_store() -> dict:
    """Taille de la base (octets) dans le conteneur en marche."""
    r = subprocess.run(["docker", "exec", CONTENEUR, "sh", "-c",
                        "du -sb /data/databases/neo4j /data/transactions/neo4j 2>/dev/null"],
                       capture_output=True, text=True)
    tailles = {}
    for ligne in r.stdout.splitlines():
        octets, chemin = ligne.split("\t")
        tailles[chemin.rsplit("/", 2)[-2]] = int(octets)
    return tailles


def sans_veille():
    """Contexte : empêche la veille automatique de Windows pendant un long calcul (rétabli à la sortie)."""
    import contextlib

    @contextlib.contextmanager
    def _ctx():
        if os.name != "nt":
            yield
            return
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
        try:
            yield
        finally:
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
    return _ctx()
