---
titre: Plantage de l'onglet Morceaux dans Progrès
type: bug
statut: a-faire
session:
fichiers:
maj: 2026-12-29 22:15
---

# 103 · Plantage de l'onglet Morceaux dans Progrès

**À faire** · bug · mis à jour le 2026-12-29 22:15

## Description

Ouvrir Progrès > Morceaux arrête l'appli dès qu'un morceau est en cours.

- **Cause** : _tiles attend (légende, icône) depuis l'ajout des icônes, mais l'appel de cet onglet (solfege/ui/screens/stats.py) ne donne que les légendes
- **Vu** : ValueError « too many values to unpack »

## Journal
