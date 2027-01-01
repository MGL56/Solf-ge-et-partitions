---
titre: Morceaux : boutons dans la carte, même affichage pas commencé ou non
type: evolution
statut: fait
session: c81e358c-6ccc-56b1-b157-5af846a28745
fichiers: solfege/ui/screens/library.py solfege/ui/screens/pieces.py solfege/core/pieces.py solfege/core/tour.py README.md docs/presentation/index.html tests/test_pieces.py
maj: 2027-01-01 12:22
---

# 124 · Morceaux : boutons dans la carte, même affichage pas commencé ou non

**Fait** · évolution · mis à jour le 2027-01-01 12:22

## Description

Un morceau jamais travaillé montre tout de suite ses passages et ses cases, comme un morceau commencé.

- **Passages** : découpage de 4 mesures proposé d'office, modifiable
- **Commencé** : seulement quand un passage a vraiment été travaillé, pas en regardant ou en écoutant

## Journal

### 2027-01-01 12:22 · Fait

« Écouter » et « Jouer » sont dans la carte du morceau, et un morceau pas commencé s'affiche comme les autres.

- **Fait** : les boutons s'ouvrent sous la ligne choisie ; « Catalogue » et « Ajouter » restent en bas
- **Fait** : passages de 4 mesures montrés d'office, rien n'est enregistré avant la première séance
- **Fait** : la ligne touchée reste sous le doigt, même dans un long morceau
- **Corrigé** : les pastilles de couleur des mains pouvaient se dessiner au mauvais endroit
- **Tests** : 710 réussis, 6 ignorés ; parcours simulés sur ordinateur
- **Reste** : essayer sur un téléphone

### 2027-01-01 12:18 · Note

Élargi après la remarque de Maxime : les boutons quittent le bas de l'écran.

- **Boutons** : « Écouter » et « Jouer » ou « Travailler » s'ouvrent sous la ligne choisie, dans la carte
- **Bas de l'écran** : « Catalogue » et « Ajouter » restent toujours visibles

### 2027-01-01 12:16 · Pris (session c81e358c)
