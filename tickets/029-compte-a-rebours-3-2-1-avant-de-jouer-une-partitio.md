---
titre: Compte à rebours 3-2-1 avant de jouer une partition
type: evolution
statut: fait
session: 067ce024-8fe8-5045-b1ca-14626a6617dc
fichiers: solfege/core/pieces.py solfege/ui/screens/pieces.py solfege/ui/metronome.py solfege/ui/practice.py tests/test_practice.py README.md
maj: 2026-12-31 16:11
---

# 029 · Compte à rebours 3-2-1 avant de jouer une partition

**Fait** · évolution · mis à jour le 2026-12-31 16:11

## Description

Remplacer « Décompte : 1…4 » par un vrai compte à rebours avant que la barre parte.

- **Compte** : 3, 2, 1, une seconde par chiffre quel que soit le tempo (demandé le 31 décembre) ; seule la lecture rythmique garde son tempo
- **Affichage** : en très gros, par-dessus la partition
- **Son** : différent du clic du métronome qui suit
- **Écrans** : passage d'un morceau (pieces.py) ; même décompte 1 à 4 dans les gammes (scales.py) et la lecture rythmique (rhythm.py)

## Journal

### 2026-12-31 16:11 · Fait

Le compte à rebours dure une seconde par chiffre, quel que soit le tempo du morceau.

- **Fait** : « Jouer », passages et gammes ; la musique part ensuite au tempo choisi, sur le « Go ! ».
- **Fait** : « Go ! » revu à l'écran dans les morceaux, les gammes et le rythme.
- **Décision** : la lecture rythmique garde son tempo, car les frappes y sont jugées sur la pulsation.
- **À savoir** : au micro, le métronome est muet ; plus rien n'y fait entendre le tempo avant de jouer.
- **Tests** : 691 OK, 10 ignorés ; durées mesurées dans l'appli à 40 et 150 bpm.

### 2026-12-31 16:10 · Pris (session 067ce024)

### 2026-12-28 22:40 · Note

Son plus doux validé par l'utilisateur, committé.

- **Reste** : l'écouter sur téléphone, et revoir à l'écran le « Go ! » des gammes et du rythme.

### 2026-12-28 15:13 · Rendu, à continuer

Son du compte à rebours remplacé par une petite lame de bois, bien plus douce ; à valider à l'écoute.

- **Fait** : son de marimba (attaque arrondie, plus grave) à la place du bip, environ 10 dB de moins à l'oreille.
- **Fait** : le micro, quand il attend une note, ne le confond pas avec elle (essai avec le détecteur de l'appli).
- **Tests** : 375 OK, dont un nouveau sur la douceur du son ; 6 ignorés.
- **Reste** : avis de l'utilisateur sur l'extrait, puis sur téléphone.
- **Reste** : revoir à l'écran le « Go ! » des gammes et du rythme.
- **Reste** : committer (accord demandé).

### 2026-12-28 15:11 · Pris (session 067ce024)

### 2026-12-22 17:29 · Rendu, à continuer

« Go ! » ajouté après 3, 2, 1, et version installée en Wi-Fi sur le téléphone : à essayer par l'utilisateur.

- **Fait** : « Go ! » sur la première note (passages, gammes, lecture rythmique).
- **Fait** : vide intermittent en haut des écrans de travail corrigé (always_overscroll=False dans practice.py).
- **Tests** : 196 OK, passage essayé sur ordinateur, 32 lancements sans décalage.
- **Reste** : avis de l'utilisateur sur téléphone (compte à rebours, son du bip, mode Micro).
- **Reste** : revoir à l'écran le « Go ! » des gammes et du rythme.
- **Reste** : committer.

### 2026-12-22 17:23 · Pris (session f86d9365)

### 2026-12-22 17:10 · Rendu, à continuer

Compte à rebours 3-2-1 et bouton « rejouer » codés, à essayer sur téléphone.

- **Fait** : 3, 2, 1 en très gros au tempo choisi (passages, gammes, lecture rythmique), quelle que soit la mesure.
- **Fait** : bip countdown.wav, distinct du clic du métronome.
- **Fait** : « Commencer » devient une flèche en boucle une fois le passage ou la gamme joué, même arrêté en cours de route.
- **Tests** : 196 OK, trois écrans essayés sur ordinateur (captures, ordre des sons).
- **Reste** : essayer sur téléphone, surtout le son du bip et le mode Micro.
- **Reste** : committer (des fichiers contiennent aussi le travail d'autres tickets non committé).

### 2026-12-22 17:08 · Note

Fichiers en plus : solfege/ui/countdown.py (nouveau) et solfege/core/daily.py.

- **Compte** : 3 pulsations partout (PassageClock, RhythmPage, Metronome.count_in)

### 2026-12-22 17:07 · Note

Ajout demandé par l'utilisateur : bouton « rejouer ».

- **Bouton** : « Commencer » devient une flèche en boucle une fois le passage déjà joué

### 2026-12-22 17:07 · Pris (session 063b9e30)
