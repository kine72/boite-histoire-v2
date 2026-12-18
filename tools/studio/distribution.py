"""Distribution des voix (distribution.yaml) : qui parle avec quelle voix, et comment."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from .script import normaliser_indication, normaliser_nom

MOTEURS = ("edge", "micro")

RYTHME_DEFAUT = {
    "meme_perso": 0.35,       # pause entre deux répliques du même personnage (s)
    "changement": 0.6,        # pause quand le personnage change
    "narrateur_dialogue": 0.8,  # pause entre narration et dialogue (dans un sens ou l'autre)
    "intro": 1.0,             # blanc en début de chapitre
    "fin": 2.0,               # blanc après la dernière réplique
}


def _pct(v) -> float:
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    return float(str(v).strip().rstrip("%").replace(",", "."))


def _hz(v) -> float:
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    return float(re.sub(r"(?i)hz", "", str(v)).strip().replace(",", "."))


def _db(v) -> float:
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    return float(re.sub(r"(?i)db", "", str(v)).strip().replace(",", "."))


def charger(chemin: str | Path) -> dict:
    data = yaml.safe_load(Path(chemin).read_text(encoding="utf-8")) or {}
    persos = {normaliser_nom(k): (v or {}) for k, v in (data.get("personnages") or {}).items()}
    for nom, p in persos.items():
        moteur = p.get("moteur", "edge")
        if moteur not in MOTEURS:
            raise ValueError(f"{nom} : moteur « {moteur} » inconnu ({', '.join(MOTEURS)})")
        if moteur == "edge" and not p.get("voix"):
            raise ValueError(f"{nom} : il manque « voix: » (ex. fr-FR-HenriNeural)")
        if moteur == "micro" and not (p.get("voix_repli") or p.get("voix")):
            raise ValueError(f"{nom} : moteur micro sans « voix_repli: » pour le brouillon")
    indications = {normaliser_indication(k): (v or {}) for k, v in (data.get("indications") or {}).items()}
    rythme = {**RYTHME_DEFAUT, **(data.get("rythme") or {})}
    return {"personnages": persos, "indications": indications, "rythme": rythme}


def _fmt_signe(v: float, unite: str) -> str:
    return f"{'+' if v >= 0 else '-'}{abs(round(v))}{unite}"


def parametres(perso: str, indications: list[str], dist: dict) -> dict:
    """Réglages Edge et gain de mixage d'une réplique, indications cumulées."""
    p = dist["personnages"][perso]
    vitesse = _pct(p.get("vitesse"))
    hauteur = _hz(p.get("hauteur"))
    volume = _pct(p.get("volume"))
    gain = _db(p.get("gain"))
    for ind in indications:
        regle = dist["indications"].get(ind)
        if not regle:
            continue
        e = regle.get("edge") or {}
        vitesse += _pct(e.get("vitesse"))
        hauteur += _hz(e.get("hauteur"))
        volume += _pct(e.get("volume"))
        gain += _db((regle.get("mix") or {}).get("gain"))
    moteur = p.get("moteur", "edge")
    return {
        "moteur": moteur,
        "voix": p.get("voix") if moteur == "edge" else (p.get("voix_repli") or p.get("voix")),
        "vitesse": _fmt_signe(max(-50, min(100, vitesse)), "%"),
        "hauteur": _fmt_signe(max(-50, min(50, hauteur)), "Hz"),
        "volume": _fmt_signe(max(-50, min(50, volume)), "%"),
        "gain_db": gain,
        "prise_obligatoire": moteur == "micro",
    }
