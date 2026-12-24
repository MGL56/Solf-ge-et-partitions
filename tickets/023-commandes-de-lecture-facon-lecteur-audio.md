---
titre: Commandes de lecture façon lecteur audio
type: evolution
statut: fait
session: 7e645df7-dceb-48ad-b84e-2befd450b51f
fichiers: solfege/ui/screens/score.py solfege/ui/widgets.py README.md
maj: 2026-12-22 15:56
---

# 023 · Commandes de lecture façon lecteur audio

**Fait** · évolution · mis à jour le 2026-12-22 15:56

## Description

La barre de lecture d'une partition reprend les codes d'un lecteur audio.

- **Boutons** : symboles lecture / pause et retour au début, à la place des mots
- **Progression** : toucher ou glisser sur la barre pour se déplacer

## Journal

### 2026-12-22 15:56 · Fait

La barre de lecture reprend les codes d'un lecteur audio.

- **Fait** : lecture / pause et retour au début en symboles, barre de progression à glisser
- **Fait** : mode réduit sur une ligne de 36 dp (60 avant) ; ses messages s'effacent après 4 s
- **Fait** : MuseScore n'est plus cité dans les textes de l'appli
- **Tests** : 179 tests OK, lecture, pause, déplacement et retour au début joués sur ordinateur
- **Reste** : README, licences et présentation web citent encore MuseScore

### 2026-12-22 15:55 · Note

Ajouts demandés par l'utilisateur en cours de route.

- **Mode réduit** : une seule ligne fine, avec la barre de progression
- **Textes** : MuseScore n'est plus cité dans l'appli ; README et licences le gardent (attribution)
- **Aussi modifiés** : server_dialog.py, home.py, library.py, pieces.py (écrans), core/library.py

### 2026-12-22 15:54 · Pris (session 7e645df7)
