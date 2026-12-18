# Atelier d'histoires — v2

Éditeur web local de packs audio au format d'archive STUdio, **plus un studio sonore** qui transforme une histoire écrite en MP3 mixé (voix, ambiances, bruitages, musique).

La v1 stable reste sur [boite-a-histoires](https://github.com/kine72/boite-a-histoires). Cette v2 sert à développer le studio sonore sans risquer de la casser.

## Lancer en local
```bash
npm install
npm run dev
```

## Fonctionnalités
- Métadonnées du pack et image de couverture 320 × 240 RGB.
- Catégories réordonnables, sons de menu et images facultatives.
- Histoires/chansons réordonnables, images, fichiers audio et découpe début/fin.
- Prévisualisation interactive monochrome du parcours issu du story.json.
- Synthèse vocale Piper en français, avec choix de voix Siwis ou Tom.
- Génération des titres et des annonces de menu à partir du texte saisi.
- Import audio manuel conservé ; conversion à l'export en MP3 mono 44,1 kHz, 128 kbit/s.
- Export ZIP avec story.json, thumbnail.png et assets nommés par SHA-1.

## Piper et confidentialité
Le modèle vocal est téléchargé lors de sa première utilisation (environ 64 Mo par voix moyenne) puis conservé dans le stockage privé du navigateur. Après téléchargement, la synthèse peut fonctionner hors ligne. Le texte saisi et les contenus du pack ne sont pas transmis à un service de synthèse distant.

## Limites à ce stade
- Les sons natifs de secours doivent encore être ajoutés au dépôt dès réception des deux MP3 fournis par l'utilisateur. En attendant, ils peuvent être générés avec Piper ou importés manuellement.
- Le micro/enregistrement direct dans l'éditeur reste à intégrer.
- La compatibilité finale du ZIP doit être vérifiée par un import réel dans STUdio puis sur la boîte. L'aperçu valide le parcours logiciel, pas le matériel physique.

## Studio sonore (v2)

Chaîne : **histoire → script balisé (écrit par Claude) → voix Edge ou prises micro → mixage → MP3 au format Lunii**.

Documentation :
- [`docs/SPEC-studio-sonore.md`](docs/SPEC-studio-sonore.md) — format du script, distribution, rendu, table de mixage (à venir).
- [`docs/GUIDE-mise-en-scene.md`](docs/GUIDE-mise-en-scene.md) — règles que Claude suit pour écrire les scripts.

### Installer (une fois, sur le PC)

Il faut Python 3.10+ et [ffmpeg](https://ffmpeg.org/) dans le PATH.

```bash
pip install -r tools/requirements.txt
```

### Générer une histoire

```bash
python -m tools.studio projets/exemple-ortie --valider   # vérifie le script, ne génère rien
python -m tools.studio projets/exemple-ortie             # voix + mixage → projets/exemple-ortie/sortie/*.mp3
python -m tools.studio projets/exemple-ortie --regenerer 3,7   # refaire les répliques 3 et 7
```

Un projet = un dossier dans `projets/` avec `script.md` et `distribution.yaml`. Sortie : un MP3 par chapitre (mono, 44,1 kHz, 128 kbit/s, -16 LUFS, sans tags), prêt à glisser dans un pack.

### Enregistrer sa voix sur certaines répliques

La génération écrit `a-enregistrer.md` : une ligne par réplique avec le nom de fichier attendu (ex. `narrateur-3f9a1c2e`). Enregistre, dépose le fichier dans `voix/prises/` (wav, mp3, m4a…), relance : la prise remplace la voix Edge pour cette réplique. Les prises ne sont jamais poussées sur GitHub (`.gitignore`).

### Bibliothèque de sons

`sons/catalogue.json` liste les sons disponibles : de vrais enregistrements **Freesound sous licence CC0**, avec titre, auteur et lien pour chacun.

```bash
python -m tools.studio.freesound                  # importe les sons décrits dans sons/freesound.yaml
python -m tools.studio.freesound pluie --forcer   # refait la pluie
```

Le script cherche sur freesound.org, garde le résultat CC0 le plus téléchargé qui respecte la durée et les mots exclus, télécharge l'aperçu haute qualité et le normalise. Un son ne te plaît pas : ajoute `id: <numéro freesound>` à son entrée dans `sons/freesound.yaml` et relance. Les sons synthétiques de dépannage restent disponibles via `python -m tools.studio.sons_synthese` (il ne remplace pas les sons Freesound).

### Choisir les voix

Edge ne sert que certaines voix et **remplace sans prévenir** une voix absente par une voix par défaut. Le générateur affiche un avertissement dans ce cas. Pour comparer des voix à l'oreille :

```bash
python -m tools.studio.voix_test        # MP3 avec propositions annoncées (enfant, grand-mère, renard)
```

### Limites connues

- Edge TTS est un service Microsoft **non officiel** : gratuit, mais il peut cesser de fonctionner sans préavis.
- Edge ne joue pas les émotions : les indications (chuchoté, inquiète…) ne changent que la vitesse, la hauteur et le volume.
- La table de mixage dans l'appli n'existe pas encore : les réglages se font dans le script.

### Tests

```bash
python -m pytest tools/studio/tests
```
