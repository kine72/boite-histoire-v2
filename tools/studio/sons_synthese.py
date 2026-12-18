"""Sons de départ fabriqués par synthèse (CC0, aucun téléchargement).

Ce sont des sons de dépannage pour que la chaîne marche tout de suite. Remplace-les
par de vrais enregistrements CC0 (Freesound…) au fur et à mesure : il suffit de garder
le même identifiant dans sons/catalogue.json.

    python -m tools.studio.sons_synthese
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np

SR = 44100
RACINE = Path(__file__).resolve().parents[2] / "sons"
rng = np.random.default_rng(72)


def t(d):
    return np.arange(int(d * SR)) / SR


def bn(n):
    return rng.standard_normal(n).astype(np.float32)


def bruit_blanc(d):
    return rng.standard_normal(int(d * SR)).astype(np.float32)


def filtre_fft(x, bas=None, haut=None, pente=1.0):
    """Passe-bande grossier par FFT (suffisant pour du bruit)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones_like(f)
    if bas:
        g *= 1 / (1 + (bas / np.maximum(f, 1)) ** (2 * pente))
    if haut:
        g *= 1 / (1 + (f / haut) ** (2 * pente))
    return np.fft.irfft(X * g, len(x)).astype(np.float32)


def rose(d):
    x = bruit_blanc(d)
    X = np.fft.rfft(x)
    f = np.maximum(np.fft.rfftfreq(len(x), 1 / SR), 20)
    return np.fft.irfft(X / np.sqrt(f), len(x)).astype(np.float32)


def brun(d):
    x = np.cumsum(bruit_blanc(d))
    x -= np.convolve(x, np.ones(2000) / 2000, mode="same")
    return x.astype(np.float32)


def norm(x, crete=0.8):
    m = np.max(np.abs(x)) or 1
    return (x / m * crete).astype(np.float32)


def lissage(x, d=0.5):
    n = max(1, int(d * SR))
    return np.convolve(x, np.ones(n) / n, mode="same")


def modulation_lente(d, vitesse=0.15, prof=0.5):
    m = lissage(rng.standard_normal(int(d * SR) // 100 + 2), 1)
    m = np.interp(np.linspace(0, len(m) - 1, int(d * SR)), np.arange(len(m)), m)
    m = (m - m.min()) / (np.ptp(m) or 1)
    return (1 - prof + prof * m).astype(np.float32)


def reverb(x, duree=1.2, mix=0.25):
    ir = bruit_blanc(duree) * np.exp(-t(duree) * 5 / duree).astype(np.float32)
    n = len(x) + len(ir)
    y = np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(ir, n), n)[: len(x)]
    return (x * (1 - mix) + norm(y, np.max(np.abs(x))) * mix).astype(np.float32)


def env(n, a=0.005, r=0.1):
    e = np.ones(n, dtype=np.float32)
    na, nr = min(n, int(a * SR)), min(n, int(r * SR))
    e[:na] = np.linspace(0, 1, na)
    e[n - nr:] *= np.exp(-np.linspace(0, 6, nr))
    return e


def placer(dst, src, temps):
    i = int(temps * SR)
    j = min(len(dst), i + len(src))
    if j > i:
        dst[i:j] += src[: j - i]


def stridulation(freq=4600):
    tt = t(0.12)
    pulses = ((0.5 + 0.5 * np.sin(2 * np.pi * 30 * tt)) ** 6).astype(np.float32)
    return np.sin(2 * np.pi * freq * tt) * pulses * env(len(tt), 0.002, 0.03)


def piaillement():
    d = rng.uniform(0.08, 0.2)
    tt = t(d)
    f0, f1 = rng.uniform(2500, 4000), rng.uniform(3000, 6000)
    ph = 2 * np.pi * np.cumsum(np.linspace(f0, f1, len(tt))) / SR
    return np.sin(ph) * env(len(tt), 0.01, d * 0.6)


# --- Ambiances (en boucle) -------------------------------------------------

def foret_nuit(d=40):
    x = filtre_fft(rose(d), 80, 1500) * 0.6 * modulation_lente(d)
    x = norm(x, 0.25)
    for _ in range(int(d * 1.5)):
        f = rng.choice([4300, 4700, 5100])
        s = 0
        debut = rng.uniform(0, d - 2)
        for k in range(rng.integers(2, 6)):
            placer(x, stridulation(f) * rng.uniform(0.04, 0.1), debut + s)
            s += 0.18
    return norm(x, 0.7)


def foret_jour(d=40):
    x = norm(filtre_fft(rose(d), 150, 3000) * modulation_lente(d), 0.2)
    for _ in range(int(d * 0.8)):
        debut = rng.uniform(0, d - 2)
        for k in range(rng.integers(1, 5)):
            placer(x, piaillement() * rng.uniform(0.05, 0.15), debut + k * 0.22)
    return norm(reverb(x, 0.8, 0.2), 0.7)


def pluie(d=40):
    x = norm(filtre_fft(bruit_blanc(d), 400, 9000) * modulation_lente(d, prof=0.25), 0.4)
    for _ in range(int(d * 25)):
        g = bruit_blanc(0.01) * env(441, 0.0005, 0.008)
        placer(x, filtre_fft(g, 2000, 10000) * rng.uniform(0.1, 0.4), rng.uniform(0, d))
    return norm(x, 0.7)


def vent(d=40):
    base = brun(d) * modulation_lente(d, prof=0.8)
    sif = filtre_fft(bruit_blanc(d), 500, 1200, 2) * modulation_lente(d, prof=0.9) * 0.3
    return norm(filtre_fft(base, 60, 800) + norm(sif, np.std(base) * 2), 0.7)


def feu(d=40):
    x = norm(filtre_fft(brun(d), 40, 400) * modulation_lente(d), 0.35)
    for _ in range(int(d * 12)):
        n = int(rng.uniform(0.002, 0.02) * SR)
        c = bn(n) * env(n, 0.0005, n / SR * 0.8)
        placer(x, filtre_fft(c, 1500, 12000) * rng.uniform(0.1, 0.6), rng.uniform(0, d))
    return norm(x, 0.7)


def ruisseau(d=40):
    x = filtre_fft(bruit_blanc(d), 300, 3000)
    tremolo = 0.6 + 0.4 * np.abs(np.sin(2 * np.pi * lissage(rng.uniform(3, 9, int(d * SR)), 0.3) * t(d)))
    return norm(reverb(x * tremolo.astype(np.float32), 0.5, 0.2), 0.6)


def grotte(d=40):
    x = norm(filtre_fft(brun(d), 30, 200), 0.3)
    for _ in range(int(d * 0.6)):
        tt = t(0.12)
        f = rng.uniform(900, 1600)
        goutte = np.sin(2 * np.pi * np.cumsum(np.linspace(f, f * 1.8, len(tt))) / SR) * env(len(tt), 0.001, 0.1)
        placer(x, goutte * rng.uniform(0.2, 0.5), rng.uniform(0, d - 1))
    return norm(reverb(x, 2.5, 0.45), 0.7)


# --- Bruitages ---------------------------------------------------------------

def porte_grince():
    d = 1.6
    tt = t(d)
    f = 180 + 120 * np.sin(2 * np.pi * 0.6 * tt) + rng.standard_normal(len(tt)).cumsum() * 0.05
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = sum(np.sin(k * ph) / k for k in range(1, 8)) * (0.6 + 0.4 * np.sin(2 * np.pi * 9 * tt) ** 2)
    return norm(reverb(x.astype(np.float32) * env(len(tt), 0.05, 0.3), 0.6, 0.2))


def porte_ferme():
    d = 0.8
    tt = t(d)
    x = np.sin(2 * np.pi * 70 * tt) * np.exp(-tt * 9) + filtre_fft(bruit_blanc(d), 100, 1500) * np.exp(-tt * 25) * 0.5
    return norm(reverb(x.astype(np.float32), 0.7, 0.3))


def pas_feuilles():
    x = np.zeros(int(2.6 * SR), dtype=np.float32)
    for k in range(5):
        n = int(0.18 * SR)
        p = filtre_fft(bn(n), 800, 7000) * env(n, 0.01, 0.15)
        placer(x, p * rng.uniform(0.6, 1), 0.1 + k * 0.5 + rng.uniform(-0.04, 0.04))
    return norm(x)


def toc_toc():
    x = np.zeros(int(1.4 * SR), dtype=np.float32)
    for k in range(3):
        tt = t(0.12)
        c = np.sin(2 * np.pi * 180 * tt) * np.exp(-tt * 45) + filtre_fft(bruit_blanc(0.12), 500, 4000) * np.exp(-tt * 80) * 0.4
        placer(x, c.astype(np.float32), 0.05 + k * 0.28)
    return norm(reverb(x, 0.5, 0.2))


def magie():
    x = np.zeros(int(2.5 * SR), dtype=np.float32)
    notes = [880, 1108.7, 1318.5, 1760, 2217.5, 2637]
    for k, f in enumerate(notes):
        tt = t(1.2)
        s = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2 * f * tt)) * np.exp(-tt * 4)
        placer(x, s.astype(np.float32) * 0.5, k * 0.09)
    return norm(reverb(x, 1.5, 0.4))


def clochette():
    tt = t(1.8)
    x = sum(np.sin(2 * np.pi * f * tt) * np.exp(-tt * a) for f, a in ((2100, 3), (5200, 6), (7600, 9)))
    return norm(reverb(x.astype(np.float32), 1.0, 0.25))


def plouf():
    tt = t(0.6)
    ph = 2 * np.pi * np.cumsum(np.linspace(300, 1200, len(tt))) / SR
    x = np.sin(ph) * np.exp(-tt * 10) + filtre_fft(bruit_blanc(0.6), 300, 5000) * np.exp(-tt * 12) * 0.6
    return norm(reverb(x.astype(np.float32), 0.6, 0.3))


def grognement_doux():
    d = 1.3
    tt = t(d)
    x = filtre_fft(bruit_blanc(d), 60, 600) * (0.5 + 0.5 * np.sin(2 * np.pi * 28 * tt)) * env(len(tt), 0.2, 0.5)
    return norm(x.astype(np.float32) + 0.3 * np.sin(2 * np.pi * 95 * tt).astype(np.float32) * env(len(tt), 0.2, 0.5))


def battement_ailes():
    x = np.zeros(int(1.6 * SR), dtype=np.float32)
    for k in range(7):
        n = int(0.12 * SR)
        placer(x, filtre_fft(bn(n), 150, 2500) * env(n, 0.03, 0.08), k * 0.2)
    return norm(x)


# --- Musique -----------------------------------------------------------------

def theme_doux():
    """Petite berceuse en boucle : arpège de do majeur / la mineur / fa / sol."""
    tempo = 0.42
    accords = [[261.6, 329.6, 392.0, 523.3], [220.0, 261.6, 329.6, 440.0],
               [174.6, 220.0, 261.6, 349.2], [196.0, 246.9, 293.7, 392.0]]
    sequence = [a for a in accords for _ in range(2)]
    d = len(sequence) * 4 * tempo + 2
    x = np.zeros(int(d * SR), dtype=np.float32)
    for i, acc in enumerate(sequence):
        for j, f in enumerate([acc[0], acc[2], acc[1], acc[3]]):
            tt = t(1.4)
            tri = 2 / np.pi * np.arcsin(np.sin(2 * np.pi * f * tt))
            placer(x, (tri * np.exp(-tt * 2.5)).astype(np.float32) * 0.3, (i * 4 + j) * tempo)
        tt = t(tempo * 4)
        placer(x, (np.sin(2 * np.pi * acc[0] / 2 * tt) * np.exp(-tt * 1.2)).astype(np.float32) * 0.25, i * 4 * tempo)
    return norm(reverb(x, 2.0, 0.35), 0.7)


SONS = {
    "foret_nuit": ("ambiance", foret_nuit, ["forêt", "nuit", "grillons"]),
    "foret_jour": ("ambiance", foret_jour, ["forêt", "jour", "oiseaux"]),
    "pluie": ("ambiance", pluie, ["pluie", "averse"]),
    "vent": ("ambiance", vent, ["vent", "tempête", "plaine"]),
    "feu_de_camp": ("ambiance", feu, ["feu", "cheminée", "camp"]),
    "ruisseau": ("ambiance", ruisseau, ["eau", "rivière", "ruisseau"]),
    "grotte": ("ambiance", grotte, ["grotte", "souterrain", "gouttes", "écho"]),
    "porte_grince": ("sfx", porte_grince, ["porte", "grincement", "ouvrir"]),
    "porte_ferme": ("sfx", porte_ferme, ["porte", "fermer", "claquer"]),
    "pas_feuilles": ("sfx", pas_feuilles, ["pas", "marcher", "feuilles"]),
    "toc_toc": ("sfx", toc_toc, ["frapper", "porte", "toc"]),
    "magie": ("sfx", magie, ["magie", "sortilège", "étincelles"]),
    "clochette": ("sfx", clochette, ["cloche", "tintement"]),
    "plouf": ("sfx", plouf, ["eau", "plouf", "goutte"]),
    "grognement_doux": ("sfx", grognement_doux, ["animal", "grognement", "créature"]),
    "battement_ailes": ("sfx", battement_ailes, ["oiseau", "ailes", "envol"]),
    "theme_doux": ("musique", theme_doux, ["berceuse", "générique", "doux"]),
}
DOSSIERS = {"ambiance": "ambiances", "sfx": "sfx", "musique": "musiques"}


def main():
    cat_path = RACINE / "catalogue.json"
    catalogue = json.loads(cat_path.read_text(encoding="utf-8")) if cat_path.exists() else {}
    for id_, (typ, f, tags) in SONS.items():
        if id_ in catalogue and catalogue[id_].get("auteur") != "synthèse boite-histoire-v2":
            print(f"  = {id_} : vrai son déjà présent, on n'y touche pas")
            continue
        pcm = f()
        rel = f"{DOSSIERS[typ]}/{id_}.ogg"
        dest = RACINE / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1",
                        "-i", "-", "-c:a", "libvorbis", "-q:a", "3", "-y", str(dest)],
                       input=pcm.astype(np.float32).tobytes(), check=True)
        catalogue[id_] = {"fichier": rel, "type": typ, "boucle": typ == "ambiance",
                          "duree": round(len(pcm) / SR, 2), "licence": "CC0",
                          "auteur": "synthèse boite-histoire-v2", "source": "tools/studio/sons_synthese.py",
                          "tags": tags}
        print(f"  ✔ {rel}")
    cat_path.write_text(json.dumps(dict(sorted(catalogue.items())), indent=1, ensure_ascii=False) + "\n",
                        encoding="utf-8")


if __name__ == "__main__":
    main()
