"""Remplace les sons de la bibliothèque par de vrais enregistrements Freesound sous licence CC0.

    python -m tools.studio.freesound              # tous les sons de sons/freesound.yaml
    python -m tools.studio.freesound pluie vent   # seulement ceux-là
    python -m tools.studio.freesound --forcer     # refaire même ceux déjà importés

Pour chaque son : recherche CC0 sur freesound.org, choix du résultat le plus téléchargé
qui respecte la durée et ne contient pas de mot exclu, téléchargement de l'aperçu
haute qualité (MP3 128 kbit/s, même licence que l'original), conversion en OGG mono
normalisé. Pour imposer un son précis : mettre `id: <numéro freesound>` dans freesound.yaml.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parents[2] / "sons"
DOSSIERS = {"ambiance": "ambiances", "sfx": "sfx", "musique": "musiques"}
LUFS = {"ambiance": -20.0, "sfx": -16.0, "musique": -18.0}
UA = {"User-Agent": "boite-histoire-v2 (usage personnel)"}
RE_PLAYER = re.compile(r'<div\s+class="bw-player"(.*?)>', re.S)
RE_ATTR = re.compile(r'data-([a-z0-9-]+)="([^"]*)"')


def _get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def chercher(requete: str, dmin: float, dmax: float) -> list[dict]:
    f = f'license:"Creative Commons 0" duration:[{dmin} TO {dmax}]'
    url = "https://freesound.org/search/?" + urllib.parse.urlencode({"q": requete, "f": f})
    page = _get(url).decode("utf-8", "replace")
    res = []
    for m in RE_PLAYER.finditer(page):
        a = {k: html.unescape(v) for k, v in RE_ATTR.findall(m.group(1))}
        if "sound-id" not in a:
            continue
        res.append({"id": int(a["sound-id"]), "titre": a.get("title", ""), "auteur": a.get("username", ""),
                    "duree": float(a.get("duration") or 0), "telechargements": int(a.get("num-downloads") or 0),
                    "mp3": a.get("mp3", "").replace("-lq.mp3", "-hq.mp3")})
    return res


def par_id(sound_id: int) -> dict:
    page = _get(f"https://freesound.org/s/{sound_id}/").decode("utf-8", "replace")
    m = RE_PLAYER.search(page)
    if not m:
        raise RuntimeError(f"son {sound_id} introuvable")
    a = {k: html.unescape(v) for k, v in RE_ATTR.findall(m.group(1))}
    if "Creative Commons 0" not in page and "CC0" not in page:
        print(f"  ⚠ {sound_id} : licence CC0 non confirmée sur la page, vérifie-la")
    return {"id": sound_id, "titre": a.get("title", ""), "auteur": a.get("username", ""),
            "duree": float(a.get("duration") or 0), "telechargements": int(a.get("num-downloads") or 0),
            "mp3": a.get("mp3", "").replace("-lq.mp3", "-hq.mp3")}


def choisir(res: list[dict], exclure: list[str]) -> dict | None:
    ex = [e.lower() for e in exclure]
    ok = [r for r in res if not any(e in r["titre"].lower() for e in ex)]
    return max(ok, key=lambda r: r["telechargements"], default=None)


def convertir(src: Path, dest: Path, typ: str, max_duree: float) -> float:
    filtres = []
    if typ == "sfx":
        filtres.append("silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                       "silenceremove=start_periods=1:start_threshold=-45dB,areverse")
    filtres.append(f"loudnorm=I={LUFS[typ]}:TP=-2:LRA=15")
    filtres.append("afade=t=in:d=0.02")
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(src), "-t", str(max_duree),
                    "-af", ",".join(filtres), "-ac", "1", "-ar", "44100", "-c:a", "libvorbis", "-q:a", "4",
                    "-y", str(dest)], check=True)
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(dest)],
                       capture_output=True, text=True)
    return round(float(r.stdout.strip()), 2)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--forcer", action="store_true")
    a = ap.parse_args(argv)
    specs = yaml.safe_load((RACINE / "freesound.yaml").read_text(encoding="utf-8"))
    cat_path = RACINE / "catalogue.json"
    catalogue = json.loads(cat_path.read_text(encoding="utf-8"))
    for sid, s in specs.items():
        if a.ids and sid not in a.ids:
            continue
        deja = str(catalogue.get(sid, {}).get("source", "")).startswith("https://freesound.org")
        if deja and not a.forcer and not s.get("id"):
            print(f"  = {sid} : déjà importé ({catalogue[sid]['source']})")
            continue
        typ = s["type"]
        try:
            if s.get("id"):
                choix = par_id(int(s["id"]))
            else:
                dmin, dmax = s.get("duree", [0.3, 600])
                choix = choisir(chercher(s["requete"], dmin, dmax), s.get("exclure", []))
            if not choix:
                print(f"  ✖ {sid} : aucun résultat CC0 pour « {s.get('requete')} »")
                continue
            with tempfile.TemporaryDirectory() as tmp:
                brut = Path(tmp) / "src.mp3"
                brut.write_bytes(_get(choix["mp3"]))
                rel = f"{DOSSIERS[typ]}/{sid}.ogg"
                duree = convertir(brut, RACINE / rel, typ, s.get("max", 90 if typ != "sfx" else 12))
        except Exception as e:  # réseau, page modifiée…
            print(f"  ✖ {sid} : {e}")
            continue
        catalogue[sid] = {"fichier": rel, "type": typ, "boucle": typ == "ambiance", "duree": duree,
                          "licence": "CC0", "auteur": choix["auteur"], "titre": choix["titre"],
                          "source": f"https://freesound.org/s/{choix['id']}/",
                          "tags": catalogue.get(sid, {}).get("tags", [])}
        print(f"  ✔ {sid:<16} ← « {choix['titre'][:60]} » par {choix['auteur']} ({duree:.0f} s)")
    cat_path.write_text(json.dumps(dict(sorted(catalogue.items())), indent=1, ensure_ascii=False) + "\n",
                        encoding="utf-8")


if __name__ == "__main__":
    main()
