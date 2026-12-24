---
titre: Bandeau du haut masqué pendant la lecture d'une partition
type: evolution
statut: fait
session: 7e645df7-dceb-48ad-b84e-2befd450b51f
fichiers: solfege/ui/screens/score.py README.md
maj: 2026-12-22 15:57
---

# 024 · Bandeau du haut masqué pendant la lecture d'une partition

**Fait** · évolution · mis à jour le 2026-12-22 15:57

## Description

Laisser toute la hauteur aux portées pendant la lecture.

- **Lecture** : le bandeau (retour, titre, crayon, zoom, menu) s'efface
- **Pause ou fin** : il revient

## Journal

### 2026-12-22 15:57 · Fait

Le bandeau du haut s'efface pendant la lecture et revient à la pause.

- **Fait** : disparition animée ; aucun clignotement prévu quand le son change de version
- **Tests** : 179 tests OK, lecture et pause jouées en portrait et en paysage sur ordinateur

### 2026-12-22 15:57 · Pris (session 7e645df7)
