"""Studio sonore : script balisé -> voix -> rendu.json -> MP3 Lunii.

    python -m tools.studio projets/mon-histoire              # tout faire
    python -m tools.studio projets/mon-histoire --valider    # vérifier le script sans rien générer
    python -m tools.studio projets/mon-histoire --sans-mix   # voix + rendu.json seulement
    python -m tools.studio projets/mon-histoire --regenerer 3,7
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
import unicodedata
from pathlib import Path

from . import distribution as distrib
from .audio import duree as duree_fichier
from .audio import exporter_mp3_lunii
from .mix import mixer
from .script import lire_script, valider
from .timeline import calculer
from .voix import liste_a_enregistrer, preparer

RACINE = Path(__file__).resolve().parents[2]


def nom_fichier(i: int, titre: str) -> str:
    base = unicodedata.normalize("NFKD", titre).encode("ascii", "ignore").decode()
    base = re.sub(r"[^A-Za-z0-9]+", "-", base).strip("-").lower()[:50] or "chapitre"
    return f"{i:02d}-{base}.mp3"


def charger_catalogue(dossier_sons: Path) -> dict:
    p = dossier_sons / "catalogue.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tools.studio", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("projet", type=Path, help="dossier contenant script.md")
    ap.add_argument("--valider", action="store_true", help="vérifier sans générer")
    ap.add_argument("--sans-mix", action="store_true", help="ne pas produire les MP3")
    ap.add_argument("--regenerer", default="", help="numéros de répliques à régénérer, ex. 3,7")
    ap.add_argument("--sons", type=Path, default=RACINE / "sons", help="dossier de la bibliothèque de sons")
    a = ap.parse_args(argv)

    projet = a.projet.resolve()
    script = lire_script((projet / "script.md").read_text(encoding="utf-8"))
    chemin_dist = projet / str(script.meta.get("distribution", "distribution.yaml"))
    try:
        dist = distrib.charger(chemin_dist)
    except (OSError, ValueError) as e:
        print(f"✖ distribution : {e}")
        return 1
    catalogue = charger_catalogue(a.sons)
    valider(script, dist, catalogue)

    nb = len(script.repliques)
    print(f"« {script.meta.get('titre', projet.name)} » — {len(script.chapitres)} chapitre(s), {nb} réplique(s)")
    for w in script.avertissements:
        print(f"  ⚠ {w}")
    for e in script.erreurs:
        print(f"  ✖ {e}")
    if script.erreurs:
        print("Corrige les erreurs ci-dessus avant de générer.")
        return 1
    (projet / "a-enregistrer.md").write_text(liste_a_enregistrer(script, dist, projet), encoding="utf-8")
    if a.valider:
        print("✔ script valide")
        return 0

    t0 = time.time()
    seulement = {int(x) for x in a.regenerer.split(",") if x.strip()} or None
    print("Voix…")
    voix = asyncio.run(preparer(script, dist, projet, seulement))
    durees_voix = {k: v["duree"] for k, v in voix.items()}
    durees_sons = {k: duree_fichier(a.sons / v["fichier"]) for k, v in catalogue.items()
                   if (a.sons / v["fichier"]).exists()}

    rendu = {"version": 1, "titre": script.meta.get("titre"), "chapitres": []}
    for i, c in enumerate(script.chapitres, 1):
        ch = calculer(c, durees_voix, durees_sons, dist["rythme"])
        for v in ch["voix"]:
            v.update({k: voix[v["num"]][k] for k in ("fichier", "source", "cle_prise", "gain_db")})
        ch["fichier"] = nom_fichier(i, c.titre)
        for w in ch["avertissements"]:
            print(f"  ⚠ {w}")
        rendu["chapitres"].append(ch)
    (projet / "rendu.json").write_text(json.dumps(rendu, indent=1, ensure_ascii=False), encoding="utf-8")
    print("✔ rendu.json")

    if not a.sans_mix:
        print("Mixage…")
        for ch in rendu["chapitres"]:
            pcm = mixer(ch, projet, a.sons, catalogue, voix)
            m = exporter_mp3_lunii(pcm, projet / "sortie" / ch["fichier"])
            print(f"  ✔ sortie/{ch['fichier']}  {ch['duree'] / 60:.1f} min  (avant normalisation : {m['input_i']} LUFS)")
        credits = sorted({f"{s}: {catalogue[s].get('auteur', '?')} — {catalogue[s].get('licence')} — "
                          f"{catalogue[s].get('source', '')}" for ch in rendu["chapitres"] for x in ch["sons"]
                          for s in [x["son"]] if str(catalogue[s].get("licence", "")).upper().startswith("CC-BY")})
        if credits:
            (projet / "sortie" / "credits.txt").write_text("\n".join(credits) + "\n", encoding="utf-8")
    manquantes = [v for v in voix.values() if "prise micro attendue" in v["source"]]
    if manquantes:
        print(f"  ✱ {len(manquantes)} prise(s) micro attendue(s) : voir a-enregistrer.md")
    print(f"Terminé en {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
