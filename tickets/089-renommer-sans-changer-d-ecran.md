---
titre: Renommer sans changer d'écran
type: bug
statut: fait
session: 3bd38809-fd68-5d40-ad97-31c88cfdd009
fichiers: solfege/ui/screens/library.py
maj: 2026-12-29 15:43
---

# 089 · Renommer sans changer d'écran

**Fait** · bug · mis à jour le 2026-12-29 15:43

## Description

Pendant le renommage, on doit rester exactement où l'on est (suite du ticket 088).

- **Partition en bas de liste** : elle sautait tout en haut et les autres disparaissaient, comme sur un autre écran
- **Morceau « En cours »** : pas de crayon, il fallait ouvrir la partition pour le renommer

## Journal

### 2026-12-29 15:43 · Fait

Le renommage se fait sans quitter la liste des yeux.

- **Fait** : la liste ne défile que du nécessaire pour laisser la place au clavier, puis revient où elle était
- **Fait** : crayon aussi sur les morceaux « En cours »
- **Tests** : 464 tests passent, 2 ignorés ; gestes simulés sur ordinateur
- **Reste** : vérifier sur le téléphone, avec le vrai clavier

### 2026-12-29 15:41 · Pris (session 3bd38809)
