---
titre: Morceaux : choisir la main d'un passage
type: evolution
statut: fait
session: c81e358c-6ccc-56b1-b157-5af846a28745
fichiers: solfege/ui/screens/pieces.py solfege/core/tour.py solfege/lang README.md docs/presentation
maj: 2026-12-31 16:12
---

# 120 · Morceaux : choisir la main d'un passage

**Fait** · évolution · mis à jour le 2026-12-31 16:12

## Description

Toucher un passage lance toujours la main gauche tant que rien n'est travaillé.

- **Demandé** : pouvoir choisir la main
- **Prévu** : une case touchable par main sur chaque ligne ; celle que lance « Commencer » est mise en valeur
- **Case vide** : ne lance rien

## Journal

### 2026-12-31 16:12 · Fait

Chaque passage a une case par main : la toucher travaille cette main.

- **Case en valeur** : celle que lancent « Commencer » et « Continuer »
- **Mesures** : les toucher lance l'étape conseillée du passage
- **Main sans note** : pas de case, l'appui ne fait rien
- **Textes** : visite guidée, 4 traductions, README, captures 10 et 21
- **Tests** : 695 réussis, 6 ignorés ; appuis simulés sur chaque colonne
- **Reste** : essai sur un téléphone

### 2026-12-31 16:11 · Pris (session c81e358c)
