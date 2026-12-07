"""Accès au miroir Parquet de Lichess sur Hugging Face : liste des fichiers, connexion DuckDB, reprises."""
from __future__ import annotations

import re
import time
from collections.abc import Callable
from typing import TypeVar

import duckdb

from data.config import HF_REPO, HF_RACINE, HF_THREADS

T = TypeVar("T")


def fichiers_du_mois(mois: str) -> list[tuple[str, int]]:
    """(url hf://, taille en octets) des fichiers Parquet du mois « AAAA-MM », triés par nom."""
    from huggingface_hub import HfApi

    annee, m = mois.split("-")
    chemin = f"data/year={annee}/month={m}"
    arbre = avec_reprises(lambda: list(HfApi().list_repo_tree(HF_REPO, repo_type="dataset",
                                                              path_in_repo=chemin)))
    res = [(f"hf://datasets/{HF_REPO}/{f.path}", f.size) for f in arbre
           if hasattr(f, "size") and f.path.endswith(".parquet")]
    return sorted(res)


def tous_les_mois() -> dict[str, tuple[int, int]]:
    """{« AAAA-MM » : (nombre de fichiers, octets)} pour toutes les partitions du miroir."""
    from huggingface_hub import HfApi

    arbre = avec_reprises(lambda: list(HfApi().list_repo_tree(HF_REPO, repo_type="dataset",
                                                              path_in_repo="data", recursive=True)))
    res: dict[str, list[int]] = {}
    for f in arbre:
        m = re.match(r"data/year=(\d{4})/month=(\d{2})/[^/]+\.parquet$", f.path)
        if m and hasattr(f, "size"):
            r = res.setdefault(f"{m[1]}-{m[2]}", [0, 0])
            r[0] += 1
            r[1] += f.size
    return {k: (v[0], v[1]) for k, v in sorted(res.items())}


def connexion(threads: int = HF_THREADS) -> duckdb.DuckDBPyConnection:
    """Connexion DuckDB avec httpfs ; `threads` borne les requêtes simultanées vers Hugging Face.
    Les erreurs HTTP transitoires (429, 5xx) sont réessayées avec un délai croissant."""
    c = duckdb.connect()
    c.sql("LOAD httpfs")
    c.sql(f"SET threads = {int(threads)}")
    c.sql("SET http_retries = 8")
    c.sql("SET http_retry_wait_ms = 2000")
    c.sql("SET http_retry_backoff = 2")
    c.sql("SET http_timeout = 120")
    return c


def avec_reprises(f: Callable[[], T], essais: int = 6, attente: float = 30.0) -> T:
    """Appelle f ; en cas d'erreur réseau (429, 5xx, coupure), attend 30 s, 60 s, 120 s… puis réessaie."""
    for i in range(essais):
        try:
            return f()
        except Exception as e:  # noqa: BLE001 — on filtre sur le message, puis on relance le reste
            msg = str(e)
            transitoire = re.search(r"\b(429|5\d\d)\b|Too Many Requests|timed out|timeout|Connection|"
                                    r"HTTP|IO Error|reset", msg, re.I)
            if not transitoire or i == essais - 1:
                raise
            d = attente * 2 ** i
            print(f"    erreur transitoire ({type(e).__name__}) ; nouvel essai dans {d:.0f} s", flush=True)
            time.sleep(d)
    raise AssertionError("inatteignable")


def url_mois(mois: str) -> str:
    annee, m = mois.split("-")
    return f"{HF_RACINE}/year={annee}/month={m}"
