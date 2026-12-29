---
titre: Écrire une partition : changer d'octave plus clairement
type: evolution
statut: fait
session: a81a9335-ddbb-5ac8-b241-7c446697150c
fichiers: solfege/ui/keyboard.py solfege/ui/screens/compose.py README.md
maj: 2026-12-29 14:59
---

# 085 · Écrire une partition : changer d'octave plus clairement

**Fait** · évolution · mis à jour le 2026-12-29 14:59

## Description

Les flèches seules ne disent pas qu'elles changent l'octave du clavier.

- **Attendu** : voir où l'on se trouve sur le piano, et des boutons qui disent grave ou aigu

## Journal

### 2026-12-29 14:59 · Fait

L'octave du clavier se change avec un piano miniature, à la place des flèches seules.

- **Fait** : piano entier au-dessus du clavier, partie affichée encadrée ; le toucher ou y glisser le doigt la déplace
- **Fait** : boutons « Grave » et « Aigu » de chaque côté en portrait
- **Fait** : « pointée » tient sur une ligne sur petit écran
- **Tests** : 428 tests OK, essai sur ordinateur en 360 et 412 de large et en paysage
- **Reste** : essai sur téléphone

### 2026-12-29 14:58 · Pris (session a81a9335)
