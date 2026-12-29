---
titre: Didacticiel à jour avec les nouveautés de l'appli
type: evolution
statut: fait
session: 9c0c6359-5db5-510a-9a75-83f8084292f1
fichiers: solfege/core/tour.py solfege/ui/tour.py solfege/ui/screens/compose.py main.py tests/test_tour.py tools/demo_data.py README.md
maj: 2026-12-29 16:04
---

# 090 · Didacticiel à jour avec les nouveautés de l'appli

**Fait** · évolution · mis à jour le 2026-12-29 16:04

## Description

La visite guidée doit décrire l'appli telle qu'elle est aujourd'hui.

- **Vérifier** chaque étape sur l'appli à jour
- **Ajouter** les nouveautés vraiment utiles, en gardant la visite courte
- **Anciens utilisateurs** : montrer seulement ce qui a changé à ceux qui ont déjà vu la visite

## Journal

### 2026-12-29 16:04 · Fait

La visite guidée présente l'appli d'aujourd'hui, et ceux qui l'ont déjà vue ne voient que les nouveautés.

- **Fait** : textes corrigés sur l'accueil, Exercices, Morceaux et la partition ouverte
- **Fait** : nouvelle visite de l'écran d'écriture d'une partition (4 étapes)
- **Fait** : version par étape (`since`, `VERSION` dans core/tour.py) ; l'augmenter quand une partie de l'appli change
- **Tests** : suite complète (472 réussis, 2 ignorés), visites jouées en portrait, paysage, petit écran et mode sombre
- **Reste** : essai sur un vrai téléphone

### 2026-12-29 16:00 · Pris (session 9c0c6359)
