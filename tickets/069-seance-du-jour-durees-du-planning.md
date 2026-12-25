---
titre: Séance du jour : durées du planning
type: bug
statut: fait
session: 97da51a4-a9ec-54dc-acc4-5210cbf74ccb
fichiers: solfege/core/daily.py solfege/ui/screens/daily.py tests/test_practice.py tests/test_levels.py README.md
maj: 2026-12-25 22:54
---

# 069 · Séance du jour : durées du planning

**Fait** · bug · mis à jour le 2026-12-25 22:54

## Description

La séance du jour ne suit pas les objectifs du planning.

- **Constat** : accueil avec Solfège 10 min et Morceaux 15 min, mais boutons « Solfège · 6 min » et « Piano · 4 min ».
- **Cause** : la séance partage un réglage de durée à part, sans lire le planning.
- **Attendu** : chaque partie dure le temps de son objectif, et le réglage à part disparaît.

## Journal

### 2026-12-25 22:54 · Fait

Chaque partie de la séance du jour dure le temps de son objectif dans le planning, et tout exercice fait monter le compteur.

- **Durées** : solfège et piano suivent chacun leur planning ; sans planning des morceaux, l'unique objectif est partagé (60 % solfège, 40 % piano).
- **Réglage à part** : supprimé, remplacé par un accès au planning.
- **Partie déjà commencée** : elle garde sa durée jusqu'au lendemain ; l'autre suit le planning.
- **Compteur** : la théorie faite hors séance ne comptait pas, c'est corrigé (lecture et questions). Le reste comptait déjà.
- **Fichiers en plus** : main.py, solfege/ui/screens/theory.py.
- **Tests** : 368 passés, 2 ignorés ; écrans parcourus sur ordinateur, pas sur téléphone.

### 2026-12-25 22:51 · Pris (session 97da51a4)
