"""Lecture d'un script d'histoire balisé (script.md).

Format décrit dans docs/SPEC-studio-sonore.md, section 3.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

import yaml

TYPES_SON = ("AMBIANCE", "MUSIQUE", "SFX")
TYPES = TYPES_SON + ("SILENCE", "CHAPITRE")
ANCRES = ("avant", "debut", "pendant", "fin", "apres")
CIBLES = ("precedente", "suivante")

RE_DIRECTIVE = re.compile(r"^\[\s*([A-Za-zÀ-ÿ]+)\b(.*)\]\s*$")
RE_REPLIQUE = re.compile(r"^([A-ZÀ-ÖØ-Þ0-9_' -]{2,40}?)\s*(?:\(([^)]*)\))?\s*:\s*(.+)$", re.S)
RE_SECONDES = re.compile(r"^([+-]?\d+(?:[.,]\d+)?)\s*s?$", re.I)
RE_DB = re.compile(r"^([+-]?\d+(?:[.,]\d+)?)\s*(?:db)?$", re.I)


def normaliser_nom(nom: str) -> str:
    """'René le renard' -> 'RENE_LE_RENARD'."""
    sans_accent = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9]+", "_", sans_accent.upper()).strip("_")


def normaliser_indication(txt: str) -> str:
    sans_accent = unicodedata.normalize("NFKD", txt.strip().lower()).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sans_accent)


@dataclass
class Replique:
    num: int
    perso: str
    texte: str
    indications: list[str]
    ligne: int


@dataclass
class Directive:
    type: str
    ligne: int
    brut: str
    son: str | None = None
    action: str | None = None  # DEBUT / FIN pour AMBIANCE et MUSIQUE
    options: dict = field(default_factory=dict)
    titre: str | None = None  # CHAPITRE
    duree: float | None = None  # SILENCE


@dataclass
class Chapitre:
    titre: str
    elements: list = field(default_factory=list)

    @property
    def repliques(self) -> list[Replique]:
        return [e for e in self.elements if isinstance(e, Replique)]


@dataclass
class Script:
    meta: dict
    chapitres: list[Chapitre]
    erreurs: list[str] = field(default_factory=list)
    avertissements: list[str] = field(default_factory=list)

    @property
    def repliques(self) -> list[Replique]:
        return [r for c in self.chapitres for r in c.repliques]


def _nombre(txt: str, motif: re.Pattern) -> float | None:
    m = motif.match(txt.strip())
    return float(m.group(1).replace(",", ".")) if m else None


def _lire_options(jetons: list[str], ligne: int, avert: list[str]) -> dict:
    opts: dict = {}
    for j in jetons:
        if "=" not in j:
            avert.append(f"ligne {ligne} : mot « {j} » ignoré (attendu clé=valeur)")
            continue
        cle, val = j.split("=", 1)
        cle = normaliser_indication(cle).replace(" ", "_")
        val = val.strip()
        if cle == "vol" or cle == "sous_voix":
            n = _nombre(val, RE_DB)
        elif cle in ("fondu", "decalage"):
            n = _nombre(val, RE_SECONDES)
        elif cle == "ancre":
            n = normaliser_indication(val)
            if n not in ANCRES:
                avert.append(f"ligne {ligne} : ancre « {val} » inconnue ({', '.join(ANCRES)})")
                continue
        elif cle == "cible":
            n = normaliser_indication(val)
            if n not in CIBLES:
                avert.append(f"ligne {ligne} : cible « {val} » inconnue ({', '.join(CIBLES)})")
                continue
        elif cle == "boucle":
            n = normaliser_indication(val) in ("oui", "o", "1", "true", "vrai")
        else:
            avert.append(f"ligne {ligne} : option « {cle} » inconnue, ignorée")
            continue
        if n is None:
            avert.append(f"ligne {ligne} : valeur « {val} » illisible pour {cle}")
            continue
        opts[cle] = n
    return opts


def _lire_directive(m: re.Match, ligne: int, brut: str, erreurs: list[str], avert: list[str]) -> Directive | None:
    typ = normaliser_nom(m.group(1))
    reste = m.group(2).strip()
    if typ not in TYPES:
        erreurs.append(f"ligne {ligne} : directive [{m.group(1)}] inconnue ({', '.join(TYPES)})")
        return None
    if typ == "CHAPITRE":
        return Directive(type=typ, ligne=ligne, brut=brut, titre=reste or None)
    jetons = reste.split()
    if typ == "SILENCE":
        d = _nombre(jetons[0], RE_SECONDES) if jetons else None
        if d is None or d < 0:
            erreurs.append(f"ligne {ligne} : [SILENCE] attend une durée, ex. [SILENCE 1.5s]")
            return None
        return Directive(type=typ, ligne=ligne, brut=brut, duree=d)
    if not jetons:
        erreurs.append(f"ligne {ligne} : [{typ}] sans identifiant de son")
        return None
    son, jetons = jetons[0].lower(), jetons[1:]
    action = None
    if typ in ("AMBIANCE", "MUSIQUE"):
        if jetons and normaliser_nom(jetons[0]) in ("DEBUT", "FIN"):
            action, jetons = normaliser_nom(jetons[0]), jetons[1:]
        else:
            erreurs.append(f"ligne {ligne} : [{typ} {son}] doit préciser DEBUT ou FIN")
            return None
    return Directive(type=typ, ligne=ligne, brut=brut, son=son, action=action,
                     options=_lire_options(jetons, ligne, avert))


def lire_script(texte: str) -> Script:
    erreurs: list[str] = []
    avert: list[str] = []
    meta: dict = {}
    lignes = texte.replace("\r\n", "\n").split("\n")
    debut = 0
    if lignes and lignes[0].strip() == "---":
        try:
            fin = next(i for i in range(1, len(lignes)) if lignes[i].strip() == "---")
            meta = yaml.safe_load("\n".join(lignes[1:fin])) or {}
            debut = fin + 1
        except StopIteration:
            erreurs.append("en-tête --- jamais refermé")
        except yaml.YAMLError as e:
            erreurs.append(f"en-tête illisible : {e}")

    chapitres: list[Chapitre] = []
    courant: Chapitre | None = None
    num = 0
    para: list[str] = []
    para_ligne = 0
    dans_commentaire = False

    def chapitre() -> Chapitre:
        nonlocal courant
        if courant is None:
            courant = Chapitre(titre=str(meta.get("titre") or "Histoire"))
            chapitres.append(courant)
        return courant

    def vider():
        nonlocal para, num
        if not para:
            return
        bloc = " ".join(s.strip() for s in para).strip()
        para = []
        m = RE_REPLIQUE.match(bloc)
        if m and not re.search(r"[a-z]", m.group(1)):
            perso = normaliser_nom(m.group(1))
            ind = [normaliser_indication(i) for i in (m.group(2) or "").split(",") if i.strip()]
            texte_rep = m.group(3).strip()
        else:
            perso, ind, texte_rep = "NARRATEUR", [], bloc
        num += 1
        chapitre().elements.append(Replique(num=num, perso=perso, texte=texte_rep, indications=ind, ligne=para_ligne))

    for i in range(debut, len(lignes)):
        n = i + 1
        brut = lignes[i]
        s = brut.strip()
        if dans_commentaire:
            if "-->" in s:
                dans_commentaire = False
            continue
        if s.startswith("<!--"):
            vider()
            dans_commentaire = "-->" not in s
            continue
        if not s:
            vider()
            continue
        if s.startswith("#"):  # titres markdown : ignorés
            vider()
            continue
        m = RE_DIRECTIVE.match(s)
        if m:
            vider()
            d = _lire_directive(m, n, s, erreurs, avert)
            if d is None:
                continue
            if d.type == "CHAPITRE":
                courant = Chapitre(titre=d.titre or f"Chapitre {len(chapitres) + 1}")
                chapitres.append(courant)
            else:
                chapitre().elements.append(d)
            continue
        if not para:
            para_ligne = n
        para.append(s)
    vider()

    chapitres = [c for c in chapitres if c.elements]
    for c in chapitres:
        if not c.repliques:
            erreurs.append(f"chapitre « {c.titre} » sans aucune réplique")
    if not chapitres:
        erreurs.append("script vide")
    return Script(meta=meta, chapitres=chapitres, erreurs=erreurs, avertissements=avert)


def valider(script: Script, distribution: dict, catalogue: dict) -> None:
    """Ajoute à script.erreurs / avertissements les problèmes de cohérence (§3.5)."""
    persos = distribution["personnages"]
    indications = distribution.get("indications", {})
    vus_ind: set[str] = set()
    for r in script.repliques:
        if r.perso not in persos:
            script.erreurs.append(f"ligne {r.ligne} : personnage {r.perso} absent de la distribution")
        for ind in r.indications:
            if ind not in indications and ind not in vus_ind:
                vus_ind.add(ind)
                script.avertissements.append(f"ligne {r.ligne} : indication « {ind} » inconnue, ignorée")
    for c in script.chapitres:
        ouverts: dict[tuple, int] = {}
        for e in c.elements:
            if not isinstance(e, Directive) or e.type not in TYPES_SON:
                continue
            info = catalogue.get(e.son)
            if info is None:
                script.erreurs.append(f"ligne {e.ligne} : son « {e.son} » absent de sons/catalogue.json")
            cle = (e.type, e.son)
            if e.action == "DEBUT":
                if cle in ouverts:
                    script.avertissements.append(f"ligne {e.ligne} : {e.type} {e.son} déjà démarrée (ligne {ouverts[cle]})")
                ouverts[cle] = e.ligne
            elif e.action == "FIN":
                if cle not in ouverts:
                    script.avertissements.append(f"ligne {e.ligne} : {e.type} {e.son} FIN sans DEBUT, ignorée")
                ouverts.pop(cle, None)
        for (typ, son), ligne in ouverts.items():
            script.avertissements.append(
                f"ligne {ligne} : {typ} {son} jamais arrêtée, fermée en fin de chapitre « {c.titre} »")
