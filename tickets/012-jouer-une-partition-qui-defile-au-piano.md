---
titre: Jouer une partition qui défile, au piano
type: evolution
statut: a-faire
session:
fichiers: solfege/ui/screens/pieces.py README.md
maj: 2026-12-22 17:32
---

# 012 · Jouer une partition qui défile, au piano

**À faire** · évolution · mis à jour le 2026-12-22 17:32

## Description

La partition défile à l'écran pendant que la personne joue au piano : elle doit jouer les bonnes notes, en rythme. (2026-12-22)

Apprentissage possible par étapes :

- main gauche, main droite ;
- sur de petites portions ;
- passage à la suite une fois la portion maîtrisée.

## Journal

### 2026-12-22 17:32 · Rendu, à continuer

Choix Micro / Clavier MIDI / Sans écoute déplacé dans un engrenage de la liste « Apprendre une partition ».

- **Fait** : engrenage sur la liste des morceaux (réglage commun à tous les passages), plus rien sur l'écran du passage.
- **Tests** : 196 OK, engrenage essayé sur ordinateur, APK en cours d'installation en Wi-Fi.
- **Reste** : retour détaillé au micro, essai en USB-MIDI, ajuster les seuils si besoin.
- **Reste** : passage automatique à la suite une fois la portion maîtrisée.
- **Reste** : committer.

### 2026-12-22 17:30 · Pris (session f86d9365)

### 2026-12-22 17:23 · Rendu, à continuer

Écoute installée en Wi-Fi sur le téléphone, premier retour de l'utilisateur : « pas trop mal ».

- **Reste** : retour détaillé au micro, essai en USB-MIDI, ajuster les seuils si besoin.
- **Reste** : passage automatique à la suite une fois la portion maîtrisée.

### 2026-12-22 17:23 · Pris (session f86d9365)

### 2026-12-22 17:07 · Rendu, à continuer

Écoute du piano pendant le travail d'un passage (micro ou MIDI), notes en vert ou rouge : codée, à essayer au piano.

- **Fait** : choix Micro / Clavier MIDI / Sans écoute sur l'écran du passage, bilan en fin de passage, retard du téléphone ajusté peu à peu (réglage play_delay).
- **Micro** : ChordDetector.java cherche les notes attendues à chaque attaque, accords compris ; métronome muet après le décompte.
- **Tests** : 196 OK, écran essayé sur ordinateur avec un piano simulé, APK 0.6.0 compilé.
- **Mesuré** sur les sons de l'appli : 98 à 100 % des notes seules entendues, 92 à 98 % en accord.
- **Reste** : installer l'APK et essayer au piano, micro puis USB-MIDI (aucun téléphone branché).
- **Reste** : ajuster les seuils du micro si besoin.
- **Reste** : passage automatique à la suite une fois la portion maîtrisée (pas fait).

### 2026-12-22 16:58 · Pris (session f86d9365)

### 2026-12-22 15:16 · Note

Le ticket 004 est codé, à essayer sur téléphone. Points à traiter ici :

- **Rythme** : micro ~140 ms de retard mesuré sur les sons de l'appli (185 ms vers do3) et `poll()` ne donne pas l'instant de l'attaque. Il faudra horodater les notes côté Java et calibrer.
- **Accords au micro** : pas gérés (YIN), il faudra vérifier la présence des notes attendues.

### 2026-12-22 15:14 · Note

**Décision de l'utilisateur** : les DEUX entrées, micro ou MIDI, au choix.

- Remplace les notes précédentes qui n'en gardaient qu'une.

### 2026-12-22 15:10 · Note

**Correction**, remplace la note précédente sur le MIDI : l'utilisateur veut le micro du téléphone, pour reconnaître les notes et le tempo joués au piano.

- Le MIDI n'est plus la cible (sortie MIDI du piano à confirmer, l'utilisateur ne savait pas ce que c'était).
- **Piste** : la partition étant connue, vérifier la présence des notes attendues et l'instant des attaques plutôt que transcrire à l'aveugle.
- **Limite** : le détecteur YIN du patch ne gère qu'une note à la fois.
- **À prévoir** : son de l'appli capté par le micro (métronome visuel ou casque).

### 2026-12-22 14:48 · Note

Le piano de l'utilisateur a une sortie MIDI : viser le MIDI, pas le micro.

- Dépend du ticket 004 (entrée MIDI, `patches/entree-midi-micro.patch`).
- S'appuyer sur les passages et leurs états du ticket 007 (fait) pour l'apprentissage par étapes.
