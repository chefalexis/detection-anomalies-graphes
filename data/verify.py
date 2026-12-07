"""Empreintes de vérification (L1b) : chaque membre du groupe vérifie qu'il a régénéré les mêmes données.

    python -m data.verify            # compare aux empreintes de référence (results/data/samples_fingerprint.json)
    python -m data.verify --ecrire   # régénère la référence à partir des données locales

- **Partie indépendante du sel**, attendue identique chez tout le monde. Pour le mois complet, G1, G2
  et G3 : q, parties, comptes, paires, Σ w_elo, Σ b_elo, Σ res, histogramme de n par paire, et
  nombre de paires avec n ≥ 10 et a ≥ 0,8.
- **Partie dépendante du sel** : SHA-256 de games.parquet pour G1, G2 et G3. Elle n'est comparée que
  si l'empreinte de contrôle HMAC(SALT, "sel-de-controle")[:8] est égale à celle de la référence.
  Cette empreinte (32 bits) ne révèle pas le sel.
- **plies.parquet (L3b), entrée séparée** : pour G1, G2 et G3, nombre de lignes, somme des plies et
  nombre de parties à moins de 20 demi-coups (indépendants du sel), et SHA-256 (dépendant du sel). Ce
  fichier vient d'une passe de 6 h 44 et se reçoit par le lien privé : s'il est absent localement, il
  n'est pas comparé, et une note le signale. Les autres contrôles ne changent pas.

Sortie : « OK », ou la liste des écarts. Code de sortie 0 si OK, 1 sinon.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import platform
import sys
from importlib import metadata
from pathlib import Path

import duckdb

from data.config import FARMING_A, FARMING_N, MOIS, PROCESSED, RESULTS_DATA

REFERENCE = RESULTS_DATA / "samples_fingerprint.json"
ECHANTILLONS = ("G1", "G2", "G3")
CLASSES_N = [("1", 1, 1), ("2", 2, 2), ("3-4", 3, 4), ("5-9", 5, 9), ("10-19", 10, 19), (">=20", 20, None)]


def controle_sel(sel: bytes) -> str:
    return hmac.digest(sel, b"sel-de-controle", "sha256").hex()[:8]


def sha256(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def mesures(c: duckdb.DuckDBPyConnection, rep: Path) -> dict:
    """Mesures indépendantes du sel d'un ensemble (games, players, pairs)."""
    g, p, pr = (f"read_parquet('{(rep / f).as_posix()}.parquet')" for f in ("games", "players", "pairs"))
    parties, s_w, s_b, s_res = c.sql(f"SELECT count(*), sum(w_elo), sum(b_elo), sum(res) FROM {g}").fetchall()[0]
    histo = c.sql("SELECT " + ", ".join(
        f"count(*) FILTER (WHERE n >= {lo}" + (f" AND n <= {hi})" if hi else ")") for _, lo, hi in CLASSES_N)
        + f" FROM {pr}").fetchall()[0]
    return {
        "parties": parties,
        "comptes": c.sql(f"SELECT count(*) FROM {p}").fetchall()[0][0],
        "paires": c.sql(f"SELECT count(*) FROM {pr}").fetchall()[0][0],
        "somme_w_elo": int(s_w),
        "somme_b_elo": int(s_b),
        "somme_res": float(s_res),
        "histogramme_n": dict(zip([k for k, _, _ in CLASSES_N], histo)),
        f"paires_n_ge_{FARMING_N}_a_ge_{FARMING_A}": c.sql(
            f"SELECT count(*) FROM {pr} WHERE n >= {FARMING_N} AND a >= {FARMING_A}").fetchall()[0][0],
    }


def mesures_plies(c: duckdb.DuckDBPyConnection, chemin: Path) -> dict:
    lignes, somme, courtes = c.sql(f"SELECT count(*), sum(plies), count(*) FILTER (WHERE plies < 20) "
                                   f"FROM read_parquet('{chemin.as_posix()}')").fetchall()[0]
    return {"lignes": lignes, "somme_plies": int(somme or 0), "plies_lt_20": courtes}


def empreinte(base: Path, nom_complet: str, q: dict[str, float], sel: bytes, mois: str = MOIS) -> dict:
    c = duckdb.connect()
    indep = {nom_complet: {"q": None, **mesures(c, base / nom_complet)}}
    for n in ECHANTILLONS:
        indep[n] = {"q": q[n], **mesures(c, base / n)}
    plies = {n: base / n / "plies.parquet" for n in ECHANTILLONS if (base / n / "plies.parquet").exists()}
    res = {
        "mois": mois,
        "independant_du_sel": indep,
        "dependant_du_sel": {
            "controle_sel": controle_sel(sel),
            "sha256_games": {n: sha256(base / n / "games.parquet") for n in ECHANTILLONS},
        },
    }
    if plies:
        res["plies"] = {"independant_du_sel": {n: mesures_plies(c, f) for n, f in plies.items()},
                        "sha256_plies": {n: sha256(f) for n, f in plies.items()}}
    c.close()
    res["produit_avec"] = {"python": platform.python_version(), **{p: metadata.version(p) for p in ("duckdb", "pyarrow")}}
    return res


def comparer_plies(ref: dict, loc: dict, meme_sel: bool) -> tuple[list[str], list[str]]:
    """Écarts et notes pour l'entrée séparée plies.parquet (comparée seulement si présente localement)."""
    ecarts, notes = [], []
    rp, lp = ref.get("plies"), loc.get("plies")
    if not rp:
        return ecarts, notes
    for n in sorted(rp["independant_du_sel"]):
        if not lp or n not in lp["independant_du_sel"]:
            notes.append(f"{n}/plies.parquet absent localement : non comparé (à recevoir par le lien privé)")
            continue
        r, l = rp["independant_du_sel"][n], lp["independant_du_sel"][n]
        for cle in sorted(set(r) | set(l)):
            if r.get(cle) != l.get(cle):
                ecarts.append(f"{n}/plies.parquet.{cle} : référence {r.get(cle)}, local {l.get(cle)}")
        if meme_sel and rp["sha256_plies"].get(n) != lp["sha256_plies"].get(n):
            ecarts.append(f"{n}/plies.parquet : SHA-256 différent (même sel)")
    return ecarts, notes


def comparer(ref: dict, loc: dict) -> tuple[list[str], str]:
    """Écarts entre la référence et l'empreinte locale ; message sur la partie dépendante du sel."""
    ecarts = []
    if ref["mois"] != loc["mois"]:
        ecarts.append(f"mois : référence {ref['mois']}, local {loc['mois']}")
    ri, li = ref["independant_du_sel"], loc["independant_du_sel"]
    for ens in sorted(set(ri) | set(li)):
        if ens not in ri or ens not in li:
            ecarts.append(f"{ens} : absent de la {'référence' if ens not in ri else 'copie locale'}")
            continue
        for cle in sorted(set(ri[ens]) | set(li[ens])):
            r, l = ri[ens].get(cle), li[ens].get(cle)
            if r != l:
                ecarts.append(f"{ens}.{cle} : référence {r}, local {l}")
    rd, ld = ref["dependant_du_sel"], loc["dependant_du_sel"]
    if rd["controle_sel"] == ld["controle_sel"]:
        note = "même sel que la référence : SHA-256 de games.parquet comparés"
        for n in ECHANTILLONS:
            if rd["sha256_games"].get(n) != ld["sha256_games"].get(n):
                ecarts.append(f"{n}/games.parquet : SHA-256 différent (même sel)")
    else:
        note = ("sel différent de la référence : SHA-256 non comparés. Les échantillons sont les mêmes, "
                "mais les hid et gid ne sont pas interchangeables avec ceux du groupe")
    return ecarts, note


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ecrire", action="store_true", help="régénérer la référence à partir des données locales")
    ap.add_argument("--base", default=None, help="répertoire des tables (défaut : data/processed)")
    a = ap.parse_args()
    base = Path(a.base) if a.base else PROCESSED
    nom_complet = f"complet_{MOIS}"
    manquants = [str(base / n / f"{f}.parquet") for n in (nom_complet, *ECHANTILLONS)
                 for f in ("games", "players", "pairs") if not (base / n / f"{f}.parquet").exists()]
    if manquants or not (base / "samples.json").exists():
        print("KO  données absentes : lancer scripts/get_data.ps1 (Windows) ou scripts/get_data.sh")
        return 1
    from data.pseudo import charger_sel

    samples = json.loads((base / "samples.json").read_text(encoding="utf-8"))
    loc = empreinte(base, nom_complet, {n: samples[n]["q"] for n in ECHANTILLONS}, charger_sel())
    if a.ecrire:
        RESULTS_DATA.mkdir(parents=True, exist_ok=True)
        REFERENCE.write_text(json.dumps(loc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"écrit : {REFERENCE.relative_to(REFERENCE.parents[2]).as_posix()}")
        return 0
    if not REFERENCE.exists():
        print(f"KO  référence absente : {REFERENCE}")
        return 1
    ref = json.loads(REFERENCE.read_text(encoding="utf-8"))
    ecarts, note = comparer(ref, loc)
    ecarts_p, notes_p = comparer_plies(ref, loc, meme_sel=ref["dependant_du_sel"]["controle_sel"]
                                        == loc["dependant_du_sel"]["controle_sel"])
    ecarts += ecarts_p
    print(f"--  {note}")
    for n in notes_p:
        print(f"--  {n}")
    if ecarts:
        print(f"KO  {len(ecarts)} écart(s) avec la référence :")
        for e in ecarts:
            print("    " + e)
        print("    Voir data/README.md, « Si data.verify échoue ».")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
