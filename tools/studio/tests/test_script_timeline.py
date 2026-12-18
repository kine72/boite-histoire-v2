import pytest

from tools.studio.distribution import RYTHME_DEFAUT, parametres
from tools.studio.script import lire_script, valider
from tools.studio.timeline import MARGE_APRES, MARGE_AVANT, calculer

DIST = {
    "personnages": {
        "NARRATEUR": {"moteur": "edge", "voix": "fr-FR-HenriNeural"},
        "ORTIE": {"moteur": "edge", "voix": "fr-FR-EloiseNeural", "vitesse": "+5%"},
        "RENARD": {"moteur": "micro", "voix_repli": "fr-FR-RemyMultilingualNeural"},
    },
    "indications": {
        "chuchote": {"edge": {"vitesse": "-10%", "volume": "-30%"}, "mix": {"gain": 4}},
        "inquiete": {"edge": {"vitesse": "+8%", "hauteur": "+3Hz"}},
    },
    "rythme": dict(RYTHME_DEFAUT),
}
CATA = {"foret": {"type": "ambiance"}, "porte": {"type": "sfx"}, "theme": {"type": "musique"}}

SCRIPT = """---
titre: Test
---

[AMBIANCE foret DEBUT fondu=2s]
La nuit tombe.
Sur deux lignes.

[SFX porte cible=precedente ancre=fin decalage=-0.2s]
ORTIE (Chuchoté, inquiète): Il y a quelqu'un ?

<!-- commentaire
sur deux lignes -->
[SILENCE 1s]
René le renard (faible): Aide-moi.

[AMBIANCE foret FIN]
"""


def test_lecture():
    s = lire_script(SCRIPT)
    assert s.erreurs == []
    assert s.meta["titre"] == "Test"
    r = s.repliques
    assert [x.perso for x in r] == ["NARRATEUR", "ORTIE", "NARRATEUR"]
    assert r[0].texte == "La nuit tombe. Sur deux lignes."
    assert r[1].indications == ["chuchote", "inquiete"]
    # « René le renard » contient des minuscules : c'est de la narration
    assert r[2].texte.startswith("René le renard")


def test_replique_majuscules_accents():
    s = lire_script("RENÉ (faible): Aide-moi.\n")
    assert s.repliques[0].perso == "RENE"


def test_validation():
    s = lire_script("[SFX inconnu]\nINCONNU: Salut.\n\n[AMBIANCE foret DEBUT]\nNarration.\n")
    valider(s, DIST, CATA)
    assert any("inconnu" in e and "catalogue" in e for e in s.erreurs)
    assert any("INCONNU" in e for e in s.erreurs)
    assert any("jamais arrêtée" in a for a in s.avertissements)


def test_directive_mal_formee():
    s = lire_script("[AMBIANCE foret]\n[SILENCE]\n[ZOUBIDA x]\nTexte.\n")
    assert len(s.erreurs) == 3


def test_parametres_cumules():
    p = parametres("ORTIE", ["chuchote", "inquiete"], DIST)
    assert p["vitesse"] == "+3%"   # +5 -10 +8
    assert p["hauteur"] == "+3Hz"
    assert p["volume"] == "-30%"
    assert p["gain_db"] == 4
    assert parametres("RENARD", [], DIST)["prise_obligatoire"] is True


def test_timeline_ancres():
    s = lire_script(SCRIPT)
    ch = s.chapitres[0]
    durees = {1: 3.0, 2: 2.0, 3: 2.5}
    r = calculer(ch, durees, {"porte": 1.2, "foret": 60.0}, DIST["rythme"])
    v = r["voix"]
    # Ambiance « avant » avec fondu 2 s : la 1re réplique attend au moins 2 s
    assert v[0]["debut"] == pytest.approx(2.0)
    amb = next(x for x in r["sons"] if x["son"] == "foret")
    assert amb["debut"] == pytest.approx(0.0)
    porte = next(x for x in r["sons"] if x["son"] == "porte")
    assert porte["debut"] == pytest.approx(v[0]["debut"] + 3.0 - 0.2)
    # Réplique 3 : pause narrateur + silence 1 s
    assert v[2]["debut"] == pytest.approx(v[1]["debut"] + 2.0 + RYTHME_DEFAUT["narrateur_dialogue"] + 1.0)
    # FIN par défaut : après la réplique précédente, fondu 3 s
    assert amb["fin"] == pytest.approx(v[2]["debut"] + 2.5 + 3.0)
    assert r["duree"] >= amb["fin"]


def test_timeline_avant_apres_pousse_les_repliques():
    s = lire_script("A.\n\n[SFX porte ancre=avant]\nB.\n\n[SFX porte cible=precedente ancre=apres]\nC.\n")
    r = calculer(s.chapitres[0], {1: 1.0, 2: 1.0, 3: 1.0}, {"porte": 2.0}, DIST["rythme"])
    v = r["voix"]
    assert v[1]["debut"] - (v[0]["debut"] + 1.0) == pytest.approx(2.0 + MARGE_AVANT)
    assert v[2]["debut"] - (v[1]["debut"] + 1.0) == pytest.approx(2.0 + MARGE_APRES)
    p1, p2 = r["sons"]
    assert p1["fin"] == pytest.approx(v[1]["debut"] - MARGE_AVANT)
    assert p2["debut"] == pytest.approx(v[1]["debut"] + 1.0)


def test_timeline_directive_en_fin_de_chapitre():
    s = lire_script("A.\n\n[SFX porte]\n")
    r = calculer(s.chapitres[0], {1: 1.0}, {"porte": 1.0}, DIST["rythme"])
    assert r["sons"][0]["ancrage"]["ancre"] == "fin"
    assert r["avertissements"]


def test_chapitres():
    s = lire_script("[CHAPITRE Un]\nA.\n\n[CHAPITRE Deux]\nB.\n")
    assert [c.titre for c in s.chapitres] == ["Un", "Deux"]


def test_musique_sans_boucle_coupee():
    s = lire_script("[MUSIQUE theme DEBUT]\nA.\n\nB.\n\n[MUSIQUE theme FIN]\n")
    r = calculer(s.chapitres[0], {1: 10.0, 2: 10.0}, {"theme": 5.0}, DIST["rythme"])
    m = r["sons"][0]
    assert m["fin"] == pytest.approx(m["debut"] + 5.0)
