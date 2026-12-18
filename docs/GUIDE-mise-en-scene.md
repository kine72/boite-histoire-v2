# Guide de mise en scène — à l'usage de Claude

Ce guide dit comment transformer une histoire en prose en **script balisé** (`script.md`) et en **distribution** (`distribution.yaml`) pour le studio sonore. Le format exact est dans `docs/SPEC-studio-sonore.md` (§3 et §4). Ici : les règles pour que le résultat **sonne bien**.

Public : enfants de 5 et 9 ans, écoute sur Lunii, souvent le soir.

---

## 1. Avant d'écrire

1. Lis `sons/catalogue.json`. **N'utilise que des identifiants qui y figurent.** S'il manque un son important, écris le script avec le son le plus proche et liste à part les sons à ajouter (identifiant proposé + description + mots-clés pour Freesound).
2. Si la série a déjà une distribution (épisode précédent), **réutilise-la telle quelle** : un personnage garde sa voix d'un épisode à l'autre.
3. Repère les scènes (lieu + moment). Une scène = une ambiance.

## 2. Découpage

- **Chapitres** (`[CHAPITRE …]`) : un par grande partie, 3 à 8 minutes chacun. Chaque chapitre devient un MP3 séparé sur la Lunii. Titre court, lisible par un enfant (il sera lu dans le menu).
- **Répliques** : une idée par paragraphe de narration, 1 à 3 phrases, **350 caractères maximum**. Edge lit mal les tunnels : coupe.
- Le narrateur ne dit pas « dit Ortie » quand la réplique est jouée par Ortie : la voix suffit. Garde-le seulement si c'est ambigu.

## 3. Écrire pour l'oreille

- Phrases courtes, sujet-verbe-complément. Pas de parenthèses ni de tirets d'incise dans le texte lu.
- Nombres en lettres quand ils sont courts (« trois pétales »).
- Points de suspension « … » pour une hésitation, point d'exclamation pour l'élan : Edge les respecte.
- Pas d'émoji, pas de markdown (gras, italique) dans les répliques.
- Noms inventés : écris-les comme ils se prononcent ; si Edge les écorche à l'écoute, propose une graphie phonétique (ex. « Brume-Basse »).
- Pas de MAJUSCULES suivies de deux-points dans la narration (`ATTENTION: …`) : l'analyseur le prendrait pour un personnage.

## 4. Les voix (distribution)

Edge ne sert que certaines voix, et **remplace sans prévenir** une voix absente par une voix par défaut. Voix françaises réellement distinctes (vérifié le 18/12/2026) : femmes `fr-FR-YvetteNeural`, `fr-BE-CharlineNeural` (légère pointe belge), `fr-CH-ArianeNeural`, `fr-CA-SylvieNeural` (accent québécois) ; hommes `fr-FR-YvesNeural` (narrateur), `fr-BE-GerardNeural`, `fr-CA-AntoineNeural`, `fr-CA-JeanNeural`, `fr-CA-ThierryNeural`. **Pas de voix d'enfant** : Yvette avec hauteur +25 à +40 Hz. N'utilise pas Denise, Eloise, Vivienne, Henri ni Remy (ce sont des doublons d'Yvette et d'Yves). Le générateur affiche un avertissement si une voix n'est pas servie ; `python -m tools.studio.voix_test` produit un MP3 de comparaison.

- Deux personnages qui se parlent ne partagent jamais la même voix. Si on manque de voix, varie `hauteur` et `vitesse` (±15 %). Au-delà de ±40 Hz, ça sonne faux.
- Créature âgée ou grosse : hauteur -4 à -8 Hz, vitesse -10 %. Petite créature : +4 à +8 Hz, +5 à +10 %.
- Le narrateur est en `moteur: edge` par défaut. Vincent enregistre parfois lui-même : il dépose ses prises, rien à changer dans le script.

## 5. Les indications de jeu

- Utilise **uniquement** les indications définies dans la distribution. Pour en ajouter une, ajoute-la d'abord dans `indications:`.
- Au maximum **deux** indications par réplique. Edge ne joue pas l'émotion : il change vitesse, hauteur et volume. Mieux vaut écrire l'émotion dans le texte (« Ortie avait la gorge serrée. ») que d'empiler les indications.
- `chuchoté` : réservé aux vrais moments de tension, pas plus de 2 ou 3 par chapitre.

## 6. Sons : la densité juste

| Élément | Règle |
|---|---|
| Ambiance | Une par scène, démarrée **avant** la première réplique de la scène (défaut), arrêtée à la fin de la scène. Jamais deux ambiances en même temps. |
| Bruitage | En moyenne **un toutes les 30 à 60 secondes**. Seulement pour une action que l'enfant doit « voir » (porte, pas, magie). Jamais sous une réplique de dialogue importante. |
| Musique | Générique au début de l'épisode, éventuellement à la fin. Jamais sous un dialogue. |
| Silence | `[SILENCE 1s]` avant une révélation ou après une question. Pas plus d'un par minute. |

Placement des bruitages :
- Action **avant** ce que dit le narrateur (« Elle poussa la porte ») → `[SFX porte_grince ancre=avant]` juste avant la réplique.
- Bruit **en réaction** à une réplique → après la réplique : `[SFX … cible=precedente ancre=fin]`.
- Bruit pendant une longue narration → `ancre=pendant`.

Volumes : laisse les défauts (ambiance -20 dB, musique -22 dB, bruitage -6 dB). Bruitage d'arrière-plan (animal au loin) : `vol=-12dB`. Ne monte jamais une ambiance au-dessus de -14 dB.

## 7. Fin de chapitre et d'épisode

- Toute ambiance ouverte est fermée explicitement (`[AMBIANCE x FIN]`) avant le chapitre suivant.
- Dernière phrase de l'épisode : calme, conclusive (c'est souvent l'heure du coucher). Musique douce possible derrière.

## 8. Vérifier avant de rendre

1. Lance `python -m tools.studio projets/<histoire> --valider` : **zéro erreur**, avertissements expliqués.
2. Relis le script en ne lisant que les lignes `[…]` : l'enchaînement des sons doit raconter la scène à lui seul.
3. Durée estimée : environ 900 caractères de texte par minute avec les voix Edge à vitesse normale.

## 9. Livrer

- `projets/<slug>/script.md` et `projets/<slug>/distribution.yaml` (ou réutiliser celle de la série).
- La liste des sons manquants, s'il y en a.
- Ne jamais écrire le prénom d'un enfant de la famille dans un projet poussé sur le dépôt public sans l'accord de Vincent.
