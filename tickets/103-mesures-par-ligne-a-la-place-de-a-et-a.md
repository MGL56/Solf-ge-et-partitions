---
titre: Mesures par ligne à la place de A− et A+
type: evolution
statut: fait
session: 62a31de0-1958-57e3-afff-955198d5a1b6
fichiers: solfege/core/engrave.py solfege/core/tour.py solfege/ui/score_view.py solfege/ui/screens/score.py solfege/ui/screens/compose.py solfege/ui/screens/pieces.py tests/test_scores.py README.md
maj: 2026-12-29 22:08
---

# 103 · Mesures par ligne à la place de A− et A+

**Fait** · évolution · mis à jour le 2026-12-29 22:08

## Description

Un seul réglage en haut d'une partition, « − 3 mesures + », remplace A− et A+ (suite du ticket 102).

- **Taille des notes** : suit le nombre de mesures ; moins de mesures, notes plus grandes
- **Automatique** : en touchant le nombre, avec le choix direct de 1 à 8
- **Perdu, accepté** : le réglage fin de la taille

## Journal

### 2026-12-29 22:08 · Fait

« − 3 mesures + », en haut d'une partition, remplace A− et A+ ; la taille des notes suit.

- **Fait** : − et + partent de ce qui est affiché ; toucher le nombre ouvre « Automatique » et le choix direct de 1 à 8
- **Taille** : entre 45 % et 175 % de la taille normale ; au-delà, un message propose de tourner l'écran
- **Retiré** : A−, A+, l'entrée « Mesures par ligne » du menu ••• et l'ancien réglage de taille (aussi pour les passages et l'écriture, revenus à la taille normale)
- **Visite guidée** : nouvelle étape « Mesures par ligne »
- **Tests** : 539 réussis, 9 ignorés ; essayé en portrait et en paysage sur ordinateur
- **Reste** : vérifier la lisibilité sur le téléphone

### 2026-12-29 22:07 · Pris (session 62a31de0)
