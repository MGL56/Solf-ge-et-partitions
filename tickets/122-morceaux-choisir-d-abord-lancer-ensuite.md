---
titre: Morceaux : choisir d'abord, lancer ensuite
type: evolution
statut: fait
session: c81e358c-6ccc-56b1-b157-5af846a28745
fichiers: solfege/ui/screens/library.py solfege/ui/screens/pieces.py solfege/ui/screens/stats.py solfege/core/tour.py solfege/lang main.py tools/demo_data.py tools/screenshots.py README.md docs/presentation
maj: 2026-12-31 16:49
---

# 122 · Morceaux : choisir d'abord, lancer ensuite

**Fait** · évolution · mis à jour le 2026-12-31 16:49

## Description

Refonte de la carte dépliée d'un morceau, d'après la maquette acceptée par Maxime.

- **Choisir** : toucher une case la choisit, le cadre bleu suit ; « Tout le morceau » est une ligne à part
- **Agir** : panneau du bas avec le nom du choix, « Écouter » et « Travailler » ou « Jouer »
- **Menu « ••• »** : nom, impression, tempo visé, découpage
- **Retiré** : l'écran des passages, qui faisait double emploi

## Journal

### 2026-12-31 16:49 · Fait

Dans « Morceaux », on choisit d'abord une case, puis on agit depuis le panneau du bas.

- **Fait** : toucher une case la choisit sans rien lancer ; ligne « Tout le morceau » ; panneau « Écouter » et « Travailler » ou « Jouer » qui nomme ce qui est choisi
- **Fait** : menu « ••• » (renommer, imprimer, réglages du morceau) ; écran des passages retiré
- **Fait** : « Écouter » sur une seule main ne joue que cette main
- **Fait** : visite guidée, traductions, README, présentation et 3 captures
- **Tests** : 709 réussis, 6 ignorés ; parcours complet simulé sur ordinateur
- **Reste** : essayer sur un téléphone, surtout le son d'une seule main

### 2026-12-31 16:45 · Pris (session c81e358c)
