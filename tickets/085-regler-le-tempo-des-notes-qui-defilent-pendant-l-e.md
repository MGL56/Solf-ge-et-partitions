---
titre: Régler le tempo des notes qui défilent pendant l'exercice
type: evolution
statut: fait
session: 7001bca6-1d35-5936-b60f-6c3e03f62ce1
fichiers: solfege/core/exercise.py solfege/core/levels.py solfege/core/journey.py solfege/ui/screens/exercise.py solfege/ui/screens/setup.py tests/test_core.py tests/test_levels.py
maj: 2026-12-29 14:55
---

# 085 · Régler le tempo des notes qui défilent pendant l'exercice

**Fait** · évolution · mis à jour le 2026-12-29 14:55

## Description

Dans « Notes qui défilent », choisir un tempo précis au lieu de lente / moyenne / rapide.

- **Pendant l'exercice** : accélérer ou ralentir sans s'arrêter
- **Ensuite** : le tempo est conservé pour l'exercice suivant

## Journal

### 2026-12-29 14:55 · Fait

Le tempo des notes qui défilent se règle avec − et +, avant et pendant l'exercice, et il est conservé.

- **Fait** : de 10 à 120 notes par minute, par pas de 5, à la place de lente / moyenne / rapide ; les notes affichées ne sautent pas quand le tempo change
- **Conservé** : pour l'exercice suivant, « Recommencer » et l'étape suivante du parcours
- **Objectifs du parcours** : c'est le tempo moyen de la séance qui compte
- **Tests** : 384 réussis, 2 ignorés ; essai à l'écran en portrait et en paysage
- **Reste** : README, présentation et démo web à mettre à jour au prochain APK

### 2026-12-29 14:53 · Pris (session 7001bca6)
