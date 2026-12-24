---
titre: Compte à rebours 3-2-1 avant de jouer une partition
type: evolution
statut: a-faire
session:
fichiers: solfege/ui/countdown.py solfege/ui/screens/pieces.py solfege/ui/screens/scales.py solfege/ui/screens/rhythm.py README.md
maj: 2026-12-22 17:29
---

# 029 · Compte à rebours 3-2-1 avant de jouer une partition

**À faire** · évolution · mis à jour le 2026-12-22 17:29

## Description

Remplacer « Décompte : 1…4 » par un vrai compte à rebours avant que la barre parte.

- **Compte** : 3, 2, 1 au tempo choisi, quelle que soit la mesure
- **Affichage** : en très gros, par-dessus la partition
- **Son** : différent du clic du métronome qui suit
- **Écrans** : passage d'un morceau (pieces.py) ; même décompte 1 à 4 dans les gammes (scales.py) et la lecture rythmique (rhythm.py)

## Journal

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
