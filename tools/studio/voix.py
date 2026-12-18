"""Préparation des voix : prises micro quand elles existent, Edge TTS sinon. Avec cache."""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import tempfile
from pathlib import Path

from .audio import nettoyer_voix
from .distribution import parametres
from .script import Replique, Script, normaliser_nom

EXTENSIONS_PRISE = (".wav", ".mp3", ".m4a", ".ogg", ".flac", ".webm")


def cle_prise(r: Replique) -> str:
    """Nom de fichier stable d'une prise : ne bouge pas si on modifie d'autres répliques."""
    h = hashlib.sha1(f"{r.perso}|{r.texte}".encode()).hexdigest()[:8]
    return f"{normaliser_nom(r.perso).lower()}-{h}"


def trouver_prise(dossier: Path, r: Replique) -> Path | None:
    for ext in EXTENSIONS_PRISE:
        p = dossier / f"{cle_prise(r)}{ext}"
        if p.exists():
            return p
    return None


def _sha1_fichier(p: Path) -> str:
    return hashlib.sha1(p.read_bytes()).hexdigest()


async def _edge(texte: str, p: dict, dest: Path, essais: int = 3) -> None:
    import edge_tts  # import tardif : pas nécessaire pour --valider

    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    derniere = None
    for n in range(essais):
        try:
            com = edge_tts.Communicate(texte, p["voix"], rate=p["vitesse"], pitch=p["hauteur"],
                                       volume=p["volume"], proxy=proxy)
            await com.save(str(dest))
            if dest.stat().st_size > 0:
                return
        except Exception as e:  # réseau capricieux : on réessaie
            derniere = e
        await asyncio.sleep(1.5 * (n + 1))
    raise RuntimeError(f"Edge TTS a échoué ({p['voix']}) : {derniere}")


async def voix_disponibles() -> set[str] | None:
    """Voix réellement servies par Edge. Une voix absente est remplacée en silence par une voix
    par défaut (constaté le 18/12/2026 : toutes les voix fr-FR féminines sortaient en Yvette)."""
    try:
        import edge_tts
        proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
        return {v["ShortName"] for v in await edge_tts.list_voices(proxy=proxy)}
    except Exception:
        return None


async def preparer(script: Script, dist: dict, projet: Path, seulement: set[int] | None = None,
                   paralleles: int = 4, journal=print) -> dict[int, dict]:
    """Renvoie {num: {fichier, duree, source, cle_prise}}."""
    cache = projet / "voix" / "cache"
    prises = projet / "voix" / "prises"
    cache.mkdir(parents=True, exist_ok=True)
    prises.mkdir(parents=True, exist_ok=True)
    index_path = cache / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else {}
    sem = asyncio.Semaphore(paralleles)
    resultat: dict[int, dict] = {}
    dispo = await voix_disponibles()
    if dispo:
        for nom, perso in dist["personnages"].items():
            v = perso.get("voix") or perso.get("voix_repli")
            if v and v not in dispo:
                journal(f"  ⚠ {nom} : la voix {v} n'est pas servie par Edge en ce moment, "
                        f"elle sortira avec une voix par défaut (python -m tools.studio.voix_test)")

    async def une(r: Replique):
        p = parametres(r.perso, r.indications, dist)
        prise = trouver_prise(prises, r)
        if prise:
            cle = "prise-" + _sha1_fichier(prise)
            source = f"micro ({prise.name})"
        else:
            sig = json.dumps({k: p[k] for k in ("voix", "vitesse", "hauteur", "volume")} | {"t": r.texte},
                             sort_keys=True, ensure_ascii=False)
            cle = "edge-" + hashlib.sha1(sig.encode()).hexdigest()
            source = f"edge ({p['voix']})"
            if p["prise_obligatoire"]:
                source += " — brouillon, prise micro attendue"
        wav = cache / f"{cle}.wav"
        force = seulement is not None and r.num in seulement
        if force or not wav.exists() or cle not in index:
            async with sem:
                if prise:
                    index[cle] = nettoyer_voix(prise, wav)
                else:
                    with tempfile.TemporaryDirectory() as tmp:
                        mp3 = Path(tmp) / "v.mp3"
                        await _edge(r.texte, p, mp3)
                        index[cle] = nettoyer_voix(mp3, wav)
                journal(f"  voix {r.num:04d} {r.perso:<12} {source}")
        resultat[r.num] = {"fichier": str(wav.relative_to(projet)), "duree": index[cle], "source": source,
                           "cle_prise": cle_prise(r), "gain_db": p["gain_db"]}

    await asyncio.gather(*(une(r) for r in script.repliques))
    index_path.write_text(json.dumps(index, indent=1))
    return resultat


def liste_a_enregistrer(script: Script, dist: dict, projet: Path) -> str:
    """Texte des répliques avec le nom de fichier attendu pour chaque prise micro."""
    prises = projet / "voix" / "prises"
    lignes = ["# Prises micro", "",
              "Enregistre une réplique, nomme le fichier comme indiqué (.wav, .mp3, .m4a…),",
              "dépose-le dans voix/prises/, puis relance la génération.", ""]
    for c in script.chapitres:
        lignes += [f"## {c.titre}", ""]
        for r in c.repliques:
            p = parametres(r.perso, r.indications, dist)
            ok = "✔" if trouver_prise(prises, r) else ("✱" if p["prise_obligatoire"] else "·")
            ind = f" ({', '.join(r.indications)})" if r.indications else ""
            lignes.append(f"{ok} {cle_prise(r)}  —  {r.perso}{ind} : {r.texte}")
        lignes.append("")
    lignes += ["✔ prise présente   ✱ prise attendue (brouillon Edge en attendant)   · Edge, prise facultative"]
    return "\n".join(lignes)
