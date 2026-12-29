---
titre: Choisir le nombre de mesures par ligne
type: evolution
statut: fait
session: 62a31de0-1958-57e3-afff-955198d5a1b6
fichiers: solfege/core/engrave.py solfege/core/storage.py solfege/core/library.py solfege/core/tour.py solfege/ui/score_view.py solfege/ui/screens/score.py tests/test_scores.py README.md
maj: 2026-12-29 21:59
---

# 102 · Choisir le nombre de mesures par ligne

**Fait** · évolution · mis à jour le 2026-12-29 21:59

## Description

Pouvoir fixer le nombre de mesures par ligne d'une partition affichée.

- **Réglage** : dans le menu ••• d'une partition, « automatique » ou de 1 à 8, retenu pour chaque partition
- **Taille** : les notes rétrécissent si la ligne est trop chargée
- **Impression** : reste automatique

## Journal

### 2026-12-29 21:59 · Fait

« Mesures par ligne » (menu ••• d'une partition) fixe leur nombre, de 1 à 8, ou le laisse automatique.

- **Fait** : effet immédiat, réglage retenu pour chaque partition et gardé dans ses copies ; notes rétrécies s'il le faut ; levée non comptée
- **Limite** : sous 45 % de la taille normale, les lignes trop chargées sont coupées en deux
- **A+** : ne dépasse pas la taille imposée par les mesures, et le dit
- **Traits fins** : au moins un pixel, sinon les portées disparaissaient par endroits
- **Automatique** : impression, passages à travailler et écriture d'une partition
- **Tests** : 539 réussis, 9 ignorés ; essayé en portrait et en paysage sur ordinateur
- **Reste** : vérifier la lisibilité sur le téléphone

### 2026-12-29 21:57 · Pris (session 62a31de0)
