---
titre: Plantage de l'onglet Morceaux dans Progrès
type: bug
statut: fait
session:
fichiers:
maj: 2026-12-29 22:22
---

# 105 · Plantage de l'onglet Morceaux dans Progrès

**Fait** · bug · mis à jour le 2026-12-29 22:22

## Description

Ouvrir Progrès > Morceaux arrête l'appli dès qu'un morceau est en cours.

- **Cause** : _tiles attend (légende, icône) depuis l'ajout des icônes, mais l'appel de cet onglet (solfege/ui/screens/stats.py) ne donne que les légendes
- **Vu** : ValueError « too many values to unpack »

## Journal

### 2026-12-29 22:22 · Fait

L'onglet Morceaux de Progrès s'ouvre de nouveau.

- **Fait** : une icône donnée à chacun des quatre chiffres, comme l'attend _tiles
- **Tests** : 545 passés, dont un nouveau qui refuse un chiffre sans icône ; onglet ouvert avec un morceau en cours
