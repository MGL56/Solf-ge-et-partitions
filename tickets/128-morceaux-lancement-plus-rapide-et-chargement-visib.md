---
titre: Morceaux : lancement plus rapide, et chargement visible
type: evolution
statut: fait
session: c81e358c-6ccc-56b1-b157-5af846a28745
fichiers: solfege/ui/score_view.py solfege/ui/screens/pieces.py solfege/ui/screens/score.py solfege/ui/screens/library.py
maj: 2027-01-01 13:06
---

# 128 · Morceaux : lancement plus rapide, et chargement visible

**Fait** · évolution · mis à jour le 2027-01-01 13:06

## Description

Entre l'appui et l'affichage d'un morceau, l'appli reste figée une ou deux secondes sur le téléphone, sans rien indiquer.

- **Cause** : la partition est lue, mise en page puis dessinée en une fois, ce qui bloque l'écran
- **Voulu** : écran ouvert tout de suite, chargement visible, attente réduite

## Journal

### 2027-01-01 13:06 · Fait

L'écran s'ouvre tout de suite, montre que la partition charge, et l'attente est réduite.

- **Cause** : lecture, mise en page et dessin faits d'un bloc, écran figé ; le ramasse-miettes de Python en doublait la durée
- **Fait** : mise en page à part et dessin par étapes, pour « Jouer » et « Écouter » ; « Commencer » attend la partition
- **Fait** : une partition déjà lue ou déjà affichée n'est pas refaite
- **Mesures sur ordinateur** (Lettre à Élise, 106 mesures) : blocage au lancement de 184 ms à moins de 50 ms ; dépliage de la carte de 194 à 69 ms
- **Tests** : 710 réussis, 6 ignorés ; parcours simulés sur ordinateur
- **Reste** : vérifier la durée sur un téléphone

### 2027-01-01 13:02 · Pris (session c81e358c)
