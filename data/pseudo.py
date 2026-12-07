"""Pseudonymisation dès l'ingestion (décision 5) et clé d'échantillonnage publique (décision 6).

- hid = HMAC-SHA256(SALT, pseudonyme en minuscules), hexadécimal, 16 premiers caractères ;
- gid = HMAC-SHA256(SALT, Site), 16 premiers caractères (Site garde sa casse : les identifiants
  de partie Lichess y sont sensibles) ;
- k   = int(SHA-256(GRAINE_PUBLIQUE + pseudonyme en minuscules)[:16], 16) / 2**64 : ne dépend pas du
  sel, n'est jamais stocké hors de data/private/.

Le sel est la chaîne SALT de .env, encodée en UTF-8 (jamais affichée, jamais écrite ailleurs).
"""
from __future__ import annotations

import hashlib
import hmac
import os

from data.config import GRAINE_PUBLIQUE, RACINE


def charger_sel() -> bytes:
    """Lit SALT dans .env (ou l'environnement). Ne l'affiche jamais."""
    from dotenv import dotenv_values

    valeur = dotenv_values(RACINE / ".env").get("SALT") or os.environ.get("SALT")
    if not valeur:
        raise SystemExit("SALT absent : créer .env à partir de .env.example (voir data/README.md)")
    return valeur.encode("utf-8")


def hid(pseudo: str, sel: bytes) -> str:
    return hmac.digest(sel, pseudo.lower().encode("utf-8"), "sha256").hex()[:16]


def gid(site: str, sel: bytes) -> str:
    return hmac.digest(sel, site.encode("utf-8"), "sha256").hex()[:16]


def cle(pseudo: str) -> float:
    """Clé d'échantillonnage publique dans [0, 1] (1,0 seulement par arrondi flottant, probabilité
    de l'ordre de 2**-54). Indépendante du sel."""
    h = hashlib.sha256((GRAINE_PUBLIQUE + pseudo.lower()).encode("utf-8")).hexdigest()
    return int(h[:16], 16) / 2**64
