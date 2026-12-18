"""Mixage d'un chapitre à partir de rendu.json : voix + ambiances + bruitages + musique."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .audio import SR, decoder

ATTAQUE = 0.15   # s, l'ambiance commence à baisser avant la voix
RETOUR = 0.4     # s, elle remonte après


def db(v: float) -> float:
    return float(10 ** (v / 20))


def boucler(pcm: np.ndarray, n: int, fondu: float = 0.08) -> np.ndarray:
    """Répète un son jusqu'à n échantillons, avec un fondu enchaîné à chaque raccord."""
    if len(pcm) >= n:
        return pcm[:n].copy()
    x = int(fondu * SR)
    if len(pcm) < 4 * x:
        return np.tile(pcm, n // len(pcm) + 1)[:n]
    rampe = np.linspace(0, 1, x, dtype=np.float32)
    out = pcm.copy()
    while len(out) < n:
        queue = out[-x:] * (1 - rampe) + pcm[:x] * rampe
        out = np.concatenate([out[:-x], queue, pcm[x:]])
    return out[:n]


def enveloppe_esquive(voix: list[dict], debut: float, n: int, attenuation_db: float) -> np.ndarray:
    """Gain (1 = normal) qui baisse de attenuation_db pendant les répliques."""
    if not attenuation_db:
        return np.ones(n, dtype=np.float32)
    bas = db(attenuation_db)
    zones: list[list[float]] = []
    for v in sorted(voix, key=lambda v: v["debut"]):
        a, b = v["debut"] - ATTAQUE, v["debut"] + v["duree"] + RETOUR
        if zones and a <= zones[-1][1]:
            zones[-1][1] = max(zones[-1][1], b)
        else:
            zones.append([a, b])
    xs, ys = [0.0], [1.0]
    for a, b in zones:
        xs += [a, a + ATTAQUE, b - RETOUR, b]
        ys += [1.0, bas, bas, 1.0]
    t = debut + np.arange(n, dtype=np.float64) / SR
    return np.interp(t, xs, ys).astype(np.float32)


def fondus(pcm: np.ndarray, fin_in: float, fin_out: float) -> np.ndarray:
    n = len(pcm)
    a = min(int(fin_in * SR), n)
    b = min(int(fin_out * SR), n)
    if a:
        pcm[:a] *= np.linspace(0, 1, a, dtype=np.float32)
    if b:
        pcm[n - b:] *= np.linspace(1, 0, b, dtype=np.float32)
    return pcm


def mixer(chap: dict, projet: Path, dossier_sons: Path, catalogue: dict, voix_info: dict[int, dict]) -> np.ndarray:
    n_total = int(chap["duree"] * SR) + SR // 10
    master = np.zeros(n_total, dtype=np.float32)
    cache_sons: dict[str, np.ndarray] = {}

    def son(id_: str) -> np.ndarray:
        if id_ not in cache_sons:
            cache_sons[id_] = decoder(dossier_sons / catalogue[id_]["fichier"])
        return cache_sons[id_]

    def poser(pcm: np.ndarray, t: float):
        i = int(round(t * SR))
        j = min(i + len(pcm), n_total)
        if j > i:
            master[i:j] += pcm[: j - i]

    for v in chap["voix"]:
        info = voix_info[v["num"]]
        pcm = decoder(projet / info["fichier"]) * db(info.get("gain_db", 0.0))
        poser(pcm, v["debut"])

    for s in chap["sons"]:
        src = son(s["son"])
        n = max(1, int((s["fin"] - s["debut"]) * SR))
        if s["piste"] == "sfx":
            pcm = src[:n].copy()
        else:
            pcm = boucler(src, n) if s["boucle"] else src[:n].copy()
        pcm = fondus(pcm, s["fondu_in"], s["fondu_out"]) * db(s["vol"])
        if s.get("sous_voix"):
            pcm *= enveloppe_esquive(chap["voix"], s["debut"], len(pcm), s["sous_voix"])
        poser(pcm, s["debut"])

    crete = float(np.max(np.abs(master))) if len(master) else 0.0
    if crete > 0.98:  # sécurité avant normalisation
        master *= 0.98 / crete
    return master
