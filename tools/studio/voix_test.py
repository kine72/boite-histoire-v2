"""Échantillonneur de voix : un MP3 où chaque proposition est annoncée puis jouée.

    python -m tools.studio.voix_test                         # propositions par défaut
    python -m tools.studio.voix_test --phrase "Bonjour !" \\
        --essai "A=fr-FR-YvetteNeural:+25Hz:+6%" --essai "B=fr-BE-CharlineNeural:-6Hz:-12%"

Sortie : echantillon-voix.mp3 dans le dossier courant (ou --sortie).
"""
from __future__ import annotations

import argparse
import asyncio
import os
import tempfile
from pathlib import Path

import numpy as np

from .audio import SR, decoder, exporter_mp3_lunii, nettoyer_voix

ANNONCEUR = "fr-FR-YvesNeural"
# Voix françaises réellement distinctes chez Edge (vérifié le 18/12/2026).
PAR_DEFAUT = [
    ("Ortie, proposition A", "fr-FR-YvetteNeural", "+25Hz", "+6%"),
    ("Ortie, proposition B", "fr-FR-YvetteNeural", "+40Hz", "+10%"),
    ("Ortie, proposition C", "fr-CH-ArianeNeural", "+30Hz", "+8%"),
    ("Ortie, proposition D", "fr-CA-SylvieNeural", "+30Hz", "+6%"),
    ("Grand-mère, proposition A", "fr-BE-CharlineNeural", "-8Hz", "-12%"),
    ("Grand-mère, proposition B", "fr-CH-ArianeNeural", "-12Hz", "-15%"),
    ("Grand-mère, proposition C", "fr-CA-SylvieNeural", "-10Hz", "-12%"),
    ("Grand-mère, proposition D", "fr-FR-YvetteNeural", "-18Hz", "-15%"),
    ("Renard, proposition A", "fr-CA-AntoineNeural", "-4Hz", "-8%"),
    ("Renard, proposition B", "fr-BE-GerardNeural", "-6Hz", "-10%"),
    ("Renard, proposition C", "fr-CA-ThierryNeural", "+0Hz", "-5%"),
    ("Renard, proposition D", "fr-CA-JeanNeural", "-8Hz", "-10%"),
]
PHRASE = "Mamie, tu as entendu ce bruit derrière la cabane ? On dirait que quelqu'un pleure."


async def _tts(texte, voix, hauteur, vitesse, dest: Path):
    import edge_tts
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    await edge_tts.Communicate(texte, voix, pitch=hauteur, rate=vitesse, proxy=proxy).save(str(dest))


async def principal(essais, phrase, sortie: Path):
    blanc = lambda d: np.zeros(int(d * SR), dtype=np.float32)
    morceaux = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for i, (titre, voix, h, v) in enumerate(essais):
            a, b = tmp / f"a{i}.mp3", tmp / f"b{i}.mp3"
            await asyncio.gather(_tts(titre + ".", ANNONCEUR, "+0Hz", "+0%", a), _tts(phrase, voix, h, v, b))
            for f in (a, b):
                nettoyer_voix(f, f.with_suffix(".wav"))
            morceaux += [decoder(a.with_suffix(".wav")) * 0.7, blanc(0.5), decoder(b.with_suffix(".wav")), blanc(1.2)]
            print(f"  ✔ {titre} : {voix} {h} {v}")
    exporter_mp3_lunii(np.concatenate(morceaux), sortie)
    print(f"✔ {sortie}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--phrase", default=PHRASE)
    ap.add_argument("--essai", action="append", default=[], help="Titre=voix:hauteur:vitesse")
    ap.add_argument("--sortie", type=Path, default=Path("echantillon-voix.mp3"))
    a = ap.parse_args(argv)
    essais = PAR_DEFAUT
    if a.essai:
        essais = []
        for e in a.essai:
            titre, reste = e.split("=", 1)
            voix, h, v = (reste.split(":") + ["+0Hz", "+0%"])[:3]
            essais.append((titre, voix, h, v))
    asyncio.run(principal(essais, a.phrase, a.sortie))


if __name__ == "__main__":
    main()
