---
titre: Lire les nuances et les accents des partitions importées
type: evolution
statut: fait
session: 9d17b29a-02d3-53bd-a6fd-3547740c9e79
fichiers: solfege/core/page_reader.py solfege/core/hairpins.py solfege/core/musicxml.py solfege/core/engrave.py solfege/core/playback.py solfege/core/phone_sound.py solfege/core/dynamics.py tests/test_dynamics.py
maj: 2026-12-29 19:09
---

# 099 · Lire les nuances et les accents des partitions importées

**Fait** · évolution · mis à jour le 2026-12-29 19:09

## Description

À l'import d'une photo ou d'un PDF, reconnaître les nuances (pp, ff…), les soufflets (crescendo, diminuendo) et les accents, puis les afficher et les jouer.

- **Nuances et accents** : le lecteur les reconnaît déjà en partie, l'appli les ignore
- **Soufflets** : le lecteur ne les connaît pas, à détecter sur l'image
- **Écoute** : volume des notes selon les nuances et les accents

## Journal

### 2026-12-29 19:09 · Fait

Les nuances, les soufflets et les accents d'une photo ou d'un PDF sont lus, dessinés et joués.

- **Fait** : pp, ff, sfz… et accents étaient reconnus par homr mais ignorés par l'appli ; soufflets cherchés sur l'image (hairpins.py)
- **Écoute** : volume de chaque note selon les nuances (dynamics.py) ; les sons déjà fabriqués sont refaits
- **Tests** : suite complète ; 6 pages d'essai jamais vues pendant la mise au point : 56 soufflets sur 56, dont 4 finissent un temps trop tard ; aucune fausse détection sur 16 images de 8 morceaux du catalogue
- **Reste** : essai sur un vrai téléphone, avec une vraie partition à soufflets
- **Reste** : les mots « cresc. » et « dim. » ne sont pas lus ; les morceaux du catalogue n'ont pas leurs nuances

### 2026-12-29 18:53 · Pris (session 9d17b29a)
