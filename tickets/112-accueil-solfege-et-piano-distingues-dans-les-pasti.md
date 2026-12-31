---
titre: Accueil : solfège et piano distingués dans les pastilles de la semaine
type: evolution
statut: fait
session: 537c7919-6007-55ca-8383-781a9e6f0c8f
fichiers: solfege/core/planning.py solfege/ui/widgets.py solfege/ui/screens/home.py tests/test_planning.py README.md
maj: 2026-12-31 11:20
---

# 112 · Accueil : solfège et piano distingués dans les pastilles de la semaine

**Fait** · évolution · mis à jour le 2026-12-31 11:20

## Description

Chaque pastille de la semaine mélange le temps de solfège et celui de piano.

- **Attendu** : voir la part de chacun dans la même pastille
- **À éviter** : une deuxième rangée de pastilles pour le piano

## Journal

### 2026-12-31 11:20 · Fait

Chaque pastille de la semaine est coupée en deux : solfège à gauche, piano à droite.

- **Fait** : mêmes couleurs qu'avant (vert, orange, rouge, bleu) pour chaque moitié, petite légende sous la rangée
- **Sans planning des morceaux** : l'objectif reste commun ; la couleur du jour va à ce qui a été travaillé
- **Semaine sans piano ni planning des morceaux** : pastilles entières, comme avant
- **Écran Planning** : inchangé, ses onglets séparent déjà les deux
- **Tests** : 689 passent, 6 ignorés ; accueil vérifié en clair et en sombre
- **Reste** : essai sur téléphone ; captures de la présentation à refaire

### 2026-12-31 11:19 · Pris (session 537c7919)
