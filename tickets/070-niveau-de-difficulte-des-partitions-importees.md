---
titre: Niveau de difficulté des partitions importées
type: evolution
statut: fait
session: 9c0c6359-5db5-510a-9a75-83f8084292f1
fichiers: solfege/core/difficulty.py solfege/core/library.py solfege/core/storage.py solfege/core/tour.py solfege/ui/screens/library.py main.py tests/test_difficulty.py README.md
maj: 2026-12-25 20:24
---

# 070 · Niveau de difficulté des partitions importées

**Fait** · évolution · mis à jour le 2026-12-25 20:24

## Description

Afficher le niveau d'une partition importée, estimé d'après ses notes.

- **Niveaux** : les mêmes que ceux des morceaux fournis
- **Critères** : calculés sur la partition, réglés pour retrouver le classement des 29 morceaux fournis
- **Affichage** : sous le nom, avec les mesures et la date

## Journal

### 2026-12-25 20:24 · Fait

Chaque partition importée affiche son niveau, avec une pastille de couleur.

- **Niveaux** : Premiers pas (vert), Débutant (bleu), Intermédiaire (ocre), Avancé (rouge) ; mêmes pastilles dans Morceaux à apprendre
- **Critères** : densité des notes, étendue, longueur, altérations, accords larges, armure ; poids dans solfege/core/difficulty.py
- **Fiabilité** : 24 des 29 morceaux fournis retrouvent leur niveau, les autres sont à un niveau près
- **Partitions déjà importées** : calculées en tâche de fond au démarrage
- **Tests** : 372 passent, 2 ignorés ; écrans vérifiés sur ordinateur

### 2026-12-25 20:22 · Pris (session 9c0c6359)
