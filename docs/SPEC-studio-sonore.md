# Studio sonore — spécification v0.1

Module de Boîte à histoires : passer d'un **script d'histoire balisé** à un **MP3 mixé** (voix, ambiances, bruitages, musique) prêt pour un pack Lunii.

Statut : v0.2 — étapes 1 à 4 codées en Python (`tools/studio`). Table de mixage dans l'appli : à faire.

Décisions du 18/12/2026 : voix **Edge + micro** uniquement ; le script balisé est **écrit par Claude** à partir de l'histoire (voir `docs/GUIDE-mise-en-scene.md`).

---

## 1. Principes

1. **Le script est la source de vérité.** Tout ce que fait la table de mixage doit pouvoir être réécrit dans le script (ou dans un fichier de réglages à côté). On peut tout régénérer à partir du script, à n'importe quel moment.
2. **Aucun temps absolu dans le script.** Les sons sont accrochés aux répliques. La durée d'une réplique n'est connue qu'une fois la voix générée : les temps sont calculés après coup, dans `rendu.json`.
3. **Les moteurs de voix sont interchangeables.** Une réplique peut venir de Piper, d'Edge TTS, de Chatterbox ou d'une prise au micro. Le reste de la chaîne ne voit pas la différence.
4. **Uniquement des ressources gratuites.** Chaque son externe garde sa licence et sa source ; les crédits sont générés automatiquement.
5. **Le navigateur fait l'édition, le mixage et l'export.** La génération des voix lourdes (Edge, Chatterbox) se fait hors du navigateur (voir §7).

---

## 2. Les fichiers d'un projet

```
mon-histoire/
├── script.md          ← l'histoire balisée (§3)
├── distribution.yaml  ← qui parle avec quelle voix (§4)
├── voix/              ← une piste par réplique, générée ou enregistrée
│   ├── 0001-narrateur.wav
│   └── 0002-ortie.wav
├── rendu.json         ← timeline calculée (§6), produite après génération
└── reglages.json      ← corrections faites dans la table de mixage (§8)
```

Les sons partagés entre projets sont dans la bibliothèque du dépôt (§5), pas dans le projet.

---

## 3. Format du script (`script.md`)

### 3.1 En-tête

```markdown
---
titre: Ortie et le renard aux yeux d'argent
serie: Ortie, guérisseuse de créatures
episode: 3
distribution: distribution.yaml
---
```

### 3.2 Les répliques

| Forme | Effet |
|---|---|
| Paragraphe sans préfixe | Lu par `NARRATEUR` |
| `ORTIE: texte` | Réplique d'un personnage déclaré dans la distribution |
| `ORTIE (chuchoté): texte` | Réplique avec une ou plusieurs indications de jeu |
| `ORTIE (chuchoté, inquiète): texte` | Indications cumulées, appliquées de gauche à droite |

- Nom du personnage : MAJUSCULES, chiffres, `_`. Les accents sont tolérés et normalisés (`RENÉ` = `RENE`).
- Une réplique = un paragraphe. Une ligne vide termine la réplique.
- Les indications doivent exister dans `distribution.yaml` (§4.2). Une indication inconnue génère un avertissement et elle est ignorée.

### 3.3 Les directives sonores

Une directive tient sur une ligne, entre crochets. Elle s'applique **par rapport à la réplique qui suit**, sauf indication contraire.

| Directive | Rôle |
|---|---|
| `[AMBIANCE id DEBUT]` | Démarre un fond sonore en boucle |
| `[AMBIANCE id FIN]` | Arrête ce fond sonore |
| `[MUSIQUE id DEBUT]` / `[MUSIQUE id FIN]` | Idem, sur la piste musique |
| `[SFX id]` | Bruitage ponctuel |
| `[SILENCE 1.5s]` | Pause ajoutée entre deux répliques |
| `[CHAPITRE Titre]` | Point de découpe : un MP3 par chapitre à l'export |

**Options** (`clé=valeur`, dans n'importe quel ordre) :

| Option | Valeurs | Par défaut | Directives |
|---|---|---|---|
| `vol` | dB, ex. `-18dB` | ambiance -20 dB, musique -22 dB, sfx -6 dB | toutes sauf SILENCE |
| `fondu` | secondes, ex. `3s` | 2 s (ambiance, musique), 0 s (sfx) | AMBIANCE, MUSIQUE, SFX |
| `ancre` | `avant`, `debut`, `pendant`, `fin`, `apres` | SFX : `debut` · DEBUT : `avant` · FIN : `fin` | SFX, AMBIANCE, MUSIQUE |
| `decalage` | secondes, signées, ex. `+0.5s` | 0 | SFX, AMBIANCE, MUSIQUE |
| `cible` | `precedente`, `suivante` | SFX et DEBUT : `suivante` · FIN : `precedente` | SFX, AMBIANCE, MUSIQUE |
| `boucle` | `oui`, `non` | `oui` (ambiance), `non` (sfx, musique) | toutes sauf SILENCE |
| `sous_voix` | dB, ex. `-8dB` | -8 dB | AMBIANCE, MUSIQUE (atténuation automatique pendant les voix) |

Comment `ancre` est calculée, par rapport à la réplique visée :

- `avant` : le son **finit** au début de la réplique, et la réplique est décalée d'autant (pause insérée). Pour un DEBUT d'ambiance ou de musique : le fondu d'entrée se fait avant la réplique.
- `debut` : le son démarre en même temps que la réplique.
- `pendant` : le son démarre au milieu de la réplique.
- `fin` : le son démarre à la fin de la réplique.
- `apres` : le son démarre à la fin de la réplique, et la réplique suivante attend qu'il soit fini.

### 3.4 Exemple complet

```markdown
---
titre: Ortie et le renard aux yeux d'argent
distribution: distribution.yaml
---

[CHAPITRE La cabane]
[AMBIANCE foret_nuit DEBUT fondu=4s]
[MUSIQUE theme_ortie DEBUT vol=-24dB]

La nuit était tombée sur la forêt de Brume-Basse.

[MUSIQUE theme_ortie FIN fondu=3s cible=precedente ancre=fin]
[SFX pas_feuilles ancre=avant]
Ortie poussa la porte de la cabane.

[SFX porte_grince cible=precedente ancre=fin decalage=-0.3s]
ORTIE (chuchoté, inquiète): Il y a quelqu'un ?

[SILENCE 1.5s]
[SFX grognement_doux vol=-10dB]
RENARD (faible): Aide-moi… ma patte…

ORTIE (doux): Ne bouge pas. Je vais te soigner.

[AMBIANCE foret_nuit FIN fondu=5s cible=precedente ancre=fin]
```

### 3.5 Erreurs vérifiées avant génération

- Personnage absent de la distribution → **bloquant**.
- Identifiant de son absent de la bibliothèque → **bloquant**.
- `AMBIANCE`/`MUSIQUE` ouverte et jamais fermée → avertissement (fermeture automatique en fin de chapitre, fondu de 3 s).
- `FIN` sans `DEBUT` → avertissement, directive ignorée.
- Directive après la dernière réplique avec `cible=suivante` → avertissement, la directive passe en `cible=precedente ancre=fin`.

---

## 4. Distribution (`distribution.yaml`)

### 4.1 Les personnages

```yaml
personnages:
  NARRATEUR:
    moteur: micro            # micro | piper | edge | azure | chatterbox
    repli: edge              # moteur utilisé tant qu'aucune prise n'existe
    voix_repli: fr-FR-HenriNeural
  ORTIE:
    moteur: edge
    voix: fr-FR-EloiseNeural # voix d'enfant, à valider à l'écoute
    vitesse: +5%
    hauteur: +2Hz
  RENARD:
    moteur: chatterbox
    reference: refs/renard.wav   # extrait de 5 à 10 s de la voix à imiter
    exageration: 0.6
    cfg: 0.4
```

Les noms de voix Edge et Azure sont **à vérifier** avec `edge-tts --list-voices` : la liste change.

### 4.2 Les indications de jeu

Elles sont converties en paramètres **selon ce que le moteur sait faire**. Une indication que le moteur ne gère pas est approchée avec ce qui existe, ou ignorée.

```yaml
indications:
  chuchoté:
    edge:       { vitesse: -10%, volume: -30%, hauteur: -2Hz }
    azure:      { style: whispering }       # si la voix l'a ; sinon même réglage qu'edge
    chatterbox: { exageration: 0.3 }
    mix:        { gain: +4dB, filtre: passe_haut_150Hz }
  inquiète:
    edge:       { vitesse: +8%, hauteur: +3Hz }
    chatterbox: { exageration: 0.7 }
  doux:
    edge:       { vitesse: -8%, hauteur: -1Hz }
    chatterbox: { exageration: 0.35 }
  faible:
    edge:       { vitesse: -15%, volume: -20% }
    chatterbox: { exageration: 0.4 }
  crié:
    edge:       { vitesse: +5%, volume: +20%, hauteur: +4Hz }
    chatterbox: { exageration: 0.9 }
```

Les indications se cumulent : vitesse et hauteur s'additionnent ; pour `exageration`, c'est la dernière indication qui l'emporte.

Ce qu'il faut savoir sur les limites :
- **Piper / Edge** : vitesse, hauteur et volume seulement. « Inquiète » ne sera jamais vraiment inquiète.
- **Azure** : des styles émotionnels pour certaines voix seulement (à vérifier en français).
- **Chatterbox** : un curseur d'intensité émotionnelle et le timbre d'un extrait de référence. Pas d'émotion nommée.
- **Micro** : c'est toi qui joues.

---

## 5. Bibliothèque de sons

```
sons/
├── catalogue.json
├── ambiances/foret_nuit.ogg
├── sfx/porte_grince.ogg
└── musiques/theme_ortie.ogg
```

```json
{
  "foret_nuit": {
    "fichier": "ambiances/foret_nuit.ogg",
    "type": "ambiance",
    "boucle": true,
    "duree": 62.4,
    "licence": "CC0",
    "auteur": "nom_freesound",
    "source": "https://freesound.org/s/000000/",
    "tags": ["forêt", "nuit", "grillons", "vent"]
  }
}
```

- Licences acceptées : **CC0** (de préférence), **CC-BY** (crédit obligatoire). Pas de licence NC si un jour quelque chose est partagé ; pas de ND.
- Les crédits CC-BY sont écrits dans `credits.txt`, exporté avec le pack.
- Format stocké : OGG Vorbis 44,1 kHz (léger, lu nativement par les navigateurs). Les ambiances en boucle sont préparées pour boucler sans clic.
- Source : téléchargement manuel depuis Freesound au départ. Une recherche Freesound intégrée (clé API gratuite) peut venir dans un second temps.

---

## 6. Rendu calculé (`rendu.json`)

Produit après génération des voix. C'est ce fichier que lit la table de mixage.

```json
{
  "version": 1,
  "chapitres": [
    {
      "titre": "La cabane",
      "duree": 48.2,
      "voix": [
        { "id": "0001", "perso": "NARRATEUR", "fichier": "voix/0001-narrateur.wav",
          "debut": 4.0, "duree": 3.1, "moteur": "micro", "texte": "La nuit était tombée…" }
      ],
      "sons": [
        { "id": "s01", "son": "foret_nuit", "piste": "ambiance",
          "debut": 0.0, "fin": 46.2, "vol": -20, "fondu_in": 4, "fondu_out": 5,
          "boucle": true, "sous_voix": -8,
          "ancrage": { "replique": "0001", "ancre": "debut", "decalage": -4.0 } }
      ]
    }
  ]
}
```

Chaque son garde son `ancrage` : si une réplique est régénérée et change de durée, la timeline est recalculée et les sons suivent.

---

## 7. Génération des voix : où ça tourne

| Moteur | Où | Coût | Remarques |
|---|---|---|---|
| Piper | Navigateur (déjà dans `src/piper.js`) | Gratuit | Hors ligne, qualité moyenne |
| Micro | Navigateur (`src/recorder.js`) | Gratuit | Une prise par réplique, refaisable |
| Edge TTS | Script Python local **ou** GitHub Actions | Gratuit | Service non officiel : peut casser sans prévenir. Impossible à appeler depuis le navigateur |
| Azure Speech | Script Python local | Offre gratuite mensuelle (plafond à vérifier) | Ne jamais mettre la clé dans l'appli web publiée |
| Chatterbox | Notebook Google Colab (GPU gratuit) **ou** PC avec GPU | Gratuit | Inutilisable en pratique sur un CPU lent |

### 7.1 Outil en ligne de commande `tools/generer.py`

```
python tools/generer.py mon-histoire/ [--moteurs edge,azure] [--seulement 0002,0005]
```

1. Lit et valide `script.md` + `distribution.yaml` (§3.5).
2. Génère les voix manquantes ou modifiées (cache par empreinte : texte + voix + paramètres).
3. Calcule `rendu.json`.
4. Optionnel `--mixer` : produit directement le MP3 avec ffmpeg, sans passer par l'appli (même logique que le skill histoire-audio).

### 7.2 Workflow GitHub Actions `generer-voix.yml` (option)

- Déclenché à la main (`workflow_dispatch`) avec le chemin du projet en paramètre.
- Lance `tools/generer.py` avec Edge, puis publie `voix/` + `rendu.json` en *artifact* téléchargeable.
- L'appli importe ce zip. Pas de jeton GitHub stocké dans l'appli en v1.

### 7.3 Notebook `tools/chatterbox.ipynb` (option)

- À ouvrir dans Colab, GPU activé.
- Prend le zip du projet, génère uniquement les répliques `moteur: chatterbox`, renvoie un zip `voix/`.

---

## 8. Table de mixage (dans l'appli)

### 8.1 Pistes

Voix · Ambiance · SFX · Musique. Une ligne de temps par chapitre.

### 8.2 Actions

| Action | Effet | Écrit dans |
|---|---|---|
| Écouter depuis ici | Lecture à partir du curseur | — |
| Solo / muet par piste | Écoute ciblée | — |
| Régénérer une réplique (Piper, dans le navigateur) | Nouvelle piste, recalcul de la timeline | `voix/` |
| Remplacer par une prise micro | Réutilise `recorder.js` | `voix/` |
| Marquer « à régénérer » (Edge, Chatterbox) | Liste exportée pour le prochain passage de `generer.py` | `reglages.json` |
| Glisser un son | Change le `decalage` en gardant l'ancrage | `reglages.json` |
| Gain d'une réplique ou d'un son | ± dB | `reglages.json` |
| Fondus | Poignées en début et fin de son | `reglages.json` |
| Pause entre deux répliques | Allonge ou raccourcit le blanc | `reglages.json` |
| Annuler / rétablir | Historique de session | — |

`reglages.json` est appliqué **par-dessus** le script. Un bouton « Reporter dans le script » réécrit les options (`vol=`, `decalage=`…) dans `script.md` pour que la correction reste la prochaine fois.

### 8.3 Mixage automatique

- Atténuation sous les voix : l'ambiance et la musique baissent de `sous_voix` dB pendant chaque réplique (attaque 150 ms, retour 400 ms).
- Pauses par défaut (réglables dans `rythme:` de la distribution) : 0,35 s même personnage ; 0,6 s changement de personnage ; 0,8 s entre narration et dialogue ; 1 s en début de chapitre ; 2 s après la dernière réplique.

---

## 9. Export

- Un MP3 par chapitre, au format validé pour la Lunii : **mono, 44,1 kHz, 128 kbit/s, sans tags, normalisé à -16 LUFS**, fondus de 50 ms aux coupes.
- Réutilise `src/mp3-worker.js`.
- Normalisation dans le navigateur : mesure de la sonie intégrée (pondération K, ITU-R BS.1770) puis gain global. Le *true peak* est limité à -1,5 dBTP par un limiteur simple. À comparer avec `ffmpeg loudnorm` sur 2 ou 3 histoires avant d'en dépendre.
- Les chapitres exportés entrent directement dans le pack en cours comme histoires (titre = `[CHAPITRE …]`, MP3 court du titre généré avec Piper ou au micro).
- `credits.txt` joint si au moins un son est en CC-BY.

---

## 10. Hors périmètre v1

- Génération de bruitages ou de musique par IA.
- Recherche Freesound intégrée.
- Appel des moteurs distants depuis l'appli (jeton GitHub, clé Azure).
- Plusieurs voix qui parlent en même temps.
- Montage libre sans script (l'outil reste piloté par le script).

---

## 11. Découpage proposé

1. **Analyseur de script** (JS, partagé avec Python via des fichiers de tests communs) : `script.md` + `distribution.yaml` → liste de répliques et de directives + erreurs §3.5.
2. **Calcul de timeline** : répliques avec durées → `rendu.json`. Tests sur les cinq ancres.
3. **`tools/generer.py`** avec Edge + cache + `--mixer` ffmpeg. *Premier résultat audible.*
4. **Bibliothèque de sons** : `catalogue.json`, 10 sons CC0 de base (forêt jour/nuit, pluie, feu, vent, porte, pas, oiseaux, ruisseau, village).
5. **Table de mixage, lecture seule** : import du zip, affichage des pistes, lecture.
6. **Table de mixage, édition** : glisser, gain, fondus, `reglages.json`, report dans le script.
7. **Remplacement micro / Piper par réplique.**
8. **Export MP3 Lunii + intégration au pack.**
9. *(Option)* Workflow Actions, puis notebook Chatterbox.

---

## 12. Questions ouvertes

- Le narrateur : toujours toi au micro, ou Edge par défaut et micro au cas par cas ?
- Une voix d'enfant crédible pour Ortie existe-t-elle dans Edge / Azure en français ? Sinon : Chatterbox avec un extrait de référence (une voix dont tu as le droit d'utiliser l'enregistrement).
- Le script `.md` est-il écrit à la main, ou généré par Claude à partir de l'histoire en prose (étape « mise en scène ») ?


---

## 13. Écarts entre cette spec et le code (v0.2)

- **Moteurs** : seuls `edge` et `micro` sont implémentés. **Toute réplique** pour laquelle une prise existe dans `voix/prises/` utilise la prise, quel que soit le moteur. `micro` signifie seulement « prise attendue » (brouillon Edge en attendant). Piper et Chatterbox ne sont pas branchés.
- **Analyseur** : en Python uniquement (`tools/studio/script.py`). L'appli lira `rendu.json`, qui contient déjà tout ce qui est calculé, au lieu de réanalyser le script.
- **Nom des prises** : `<perso>-<empreinte du texte>.wav`, listé dans `a-enregistrer.md`. Le nom ne change pas si on modifie d'autres répliques ; il change si on modifie le texte de cette réplique (et il faut alors la réenregistrer).
- **Indications** : seuls `edge` et `mix.gain` sont lus. `azure` et `chatterbox` sont ignorés.
- **Sons** : importés de Freesound en CC0 (`tools/studio/freesound.py`, réglages dans `sons/freesound.yaml`). Aperçus haute qualité (MP3 128 kbit/s), normalisés : ambiances -20 LUFS, bruitages -16 LUFS, musique -18 LUFS. Sons synthétiques de secours : `tools/studio/sons_synthese.py`.
- **Voix Edge** : seules certaines voix sont servies ; les autres sont remplacées sans erreur par une voix par défaut. Le générateur vérifie la liste à chaque lancement. Échantillonneur : `tools/studio/voix_test.py`.
