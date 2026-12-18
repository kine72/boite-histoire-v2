"""Calcul de la ligne de temps d'un chapitre (rendu.json, §6 de la spec).

Les sons sont accrochés aux répliques : on ne connaît les temps qu'une fois
la durée de chaque réplique connue.
"""
from __future__ import annotations

from .script import Chapitre, Directive, Replique

DEFAUTS = {
    "SFX": {"vol": -6.0, "fondu": 0.0, "boucle": False, "cible": "suivante", "ancre": "debut"},
    ("AMBIANCE", "DEBUT"): {"vol": -20.0, "fondu": 3.0, "boucle": True, "sous_voix": -8.0,
                            "cible": "suivante", "ancre": "avant"},
    ("MUSIQUE", "DEBUT"): {"vol": -22.0, "fondu": 2.0, "boucle": False, "sous_voix": -10.0,
                           "cible": "suivante", "ancre": "avant"},
    ("AMBIANCE", "FIN"): {"fondu": 3.0, "cible": "precedente", "ancre": "fin"},
    ("MUSIQUE", "FIN"): {"fondu": 3.0, "cible": "precedente", "ancre": "fin"},
}
MARGE_AVANT = 0.15   # blanc entre un bruitage « avant » et la réplique
MARGE_APRES = 0.3    # blanc entre un bruitage « après » et la réplique suivante
FERMETURE_AUTO = 3.0  # fondu des ambiances jamais arrêtées


def _options(d: Directive) -> dict:
    cle = "SFX" if d.type == "SFX" else (d.type, d.action)
    return {**DEFAUTS[cle], **d.options}


def _pause(prec: Replique, cour: Replique, rythme: dict) -> float:
    if prec.perso == cour.perso:
        return rythme["meme_perso"]
    if "NARRATEUR" in (prec.perso, cour.perso):
        return rythme["narrateur_dialogue"]
    return rythme["changement"]


def calculer(chap: Chapitre, durees_voix: dict[int, float], durees_sons: dict[str, float],
             rythme: dict) -> dict:
    avert: list[str] = []
    elems = chap.elements
    idx_rep = [i for i, e in enumerate(elems) if isinstance(e, Replique)]
    reps = [elems[i] for i in idx_rep]
    pos_rep = {elems[i].num: k for k, i in enumerate(idx_rep)}

    # 1. À quelle réplique s'accroche chaque directive ?
    silences = [0.0] * (len(reps) + 1)  # silences[k] : avant la réplique k (dernier : après la fin)
    accroches: list[tuple[Directive, dict, int]] = []
    for i, e in enumerate(elems):
        if not isinstance(e, Directive):
            continue
        suivante = next((pos_rep[elems[j].num] for j in idx_rep if j > i), None)
        precedente = next((pos_rep[elems[j].num] for j in reversed(idx_rep) if j < i), None)
        if e.type == "SILENCE":
            silences[len(reps) if suivante is None else suivante] += e.duree
            continue
        o = _options(e)
        cible = suivante if o["cible"] == "suivante" else precedente
        if cible is None:
            if o["cible"] == "suivante":
                cible, o["cible"], o["ancre"] = precedente, "precedente", "fin"
            else:
                cible, o["cible"], o["ancre"] = suivante, "suivante", "avant"
            avert.append(f"ligne {e.ligne} : pas de réplique {'après' if o['cible'] == 'precedente' else 'avant'}, "
                         f"son accroché en {o['cible']}/{o['ancre']}")
        accroches.append((e, o, cible))

    def lead(e: Directive, o: dict) -> float:
        if e.type == "SFX":
            return durees_sons.get(e.son, 0.0) + MARGE_AVANT
        return o["fondu"]

    besoin_avant = [0.0] * len(reps)
    besoin_apres = [0.0] * len(reps)
    for e, o, k in accroches:
        if o["ancre"] == "avant":
            besoin_avant[k] = max(besoin_avant[k], lead(e, o) - min(0.0, o.get("decalage", 0.0)))
        elif o["ancre"] == "apres":
            d = durees_sons.get(e.son, 0.0) if e.type == "SFX" else o["fondu"]
            besoin_apres[k] = max(besoin_apres[k], d + o.get("decalage", 0.0) + MARGE_APRES)

    # 2. Placement des répliques.
    voix = []
    t = 0.0
    for k, r in enumerate(reps):
        dur = durees_voix[r.num]
        if k == 0:
            debut = max(rythme["intro"] + silences[0], besoin_avant[0])
        else:
            pause = _pause(reps[k - 1], r, rythme) + silences[k]
            debut = t + max(pause, besoin_avant[k], besoin_apres[k - 1])
        voix.append({"num": r.num, "perso": r.perso, "debut": round(debut, 3), "duree": round(dur, 3),
                     "texte": r.texte, "indications": r.indications})
        t = debut + dur
    fin_voix = t

    # 3. Placement des sons.
    def ancrage(e: Directive, o: dict, k: int) -> float:
        v = voix[k]
        a = o["ancre"]
        if a == "avant":
            base = v["debut"] - lead(e, o)
        elif a == "debut":
            base = v["debut"]
        elif a == "pendant":
            base = v["debut"] + v["duree"] / 2
        else:  # fin, apres
            base = v["debut"] + v["duree"]
        return base + o.get("decalage", 0.0)

    sons = []
    ouverts: dict[tuple, dict] = {}
    n = 0
    for e, o, k in accroches:
        T = ancrage(e, o, k)
        if T < 0:
            avert.append(f"ligne {e.ligne} : {e.type} {e.son} démarrerait avant le début, ramené à 0 s")
            T = 0.0
        acc = {"replique": voix[k]["num"], "ancre": o["ancre"], "cible": o["cible"],
               "decalage": o.get("decalage", 0.0)}
        if e.type == "SFX":
            n += 1
            d = durees_sons.get(e.son, 0.0)
            sons.append({"id": f"s{n:03d}", "son": e.son, "piste": "sfx", "debut": round(T, 3),
                         "fin": round(T + d, 3), "vol": o["vol"], "fondu_in": o["fondu"], "fondu_out": o["fondu"],
                         "boucle": False, "sous_voix": 0.0, "ancrage": acc, "ligne": e.ligne})
        elif e.action == "DEBUT":
            n += 1
            ev = {"id": f"s{n:03d}", "son": e.son, "piste": e.type.lower(), "debut": round(T, 3), "fin": None,
                  "vol": o["vol"], "fondu_in": o["fondu"], "fondu_out": FERMETURE_AUTO, "boucle": o["boucle"],
                  "sous_voix": o.get("sous_voix", 0.0), "ancrage": acc, "ligne": e.ligne}
            ouverts[(e.type, e.son)] = ev
            sons.append(ev)
        else:  # FIN
            ev = ouverts.pop((e.type, e.son), None)
            if ev is None:
                continue
            ev["fin"] = round(max(T + o["fondu"], ev["debut"] + 0.1), 3)
            ev["fondu_out"] = o["fondu"]
            ev["ancrage_fin"] = acc
    for ev in ouverts.values():
        ev["fin"] = round(fin_voix + rythme["fin"] + FERMETURE_AUTO / 2, 3)

    # Musique sans boucle : s'arrête à la fin du fichier.
    for ev in sons:
        if ev["piste"] != "sfx" and not ev["boucle"]:
            d = durees_sons.get(ev["son"])
            if d and ev["debut"] + d < ev["fin"]:
                ev["fin"] = round(ev["debut"] + d, 3)
                ev["fondu_out"] = min(ev["fondu_out"], d / 4)

    duree = max([fin_voix + rythme["fin"]] + [s["fin"] for s in sons])
    return {"titre": chap.titre, "duree": round(duree, 3), "voix": voix,
            "sons": sorted(sons, key=lambda s: s["debut"]), "avertissements": avert}
