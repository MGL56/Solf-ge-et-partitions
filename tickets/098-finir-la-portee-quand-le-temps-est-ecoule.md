---
titre: Finir la portée quand le temps est écoulé
type: evolution
statut: fait
session: dc1b598a-291d-59cc-b0e4-d349672136cf
fichiers: solfege/core/exercise.py solfege/ui/screens/exercise.py tests/test_core.py README.md
maj: 2026-12-29 17:59
---

# 098 · Finir la portée quand le temps est écoulé

**Fait** · évolution · mis à jour le 2026-12-29 17:59

## Description

Dans « Notes qui défilent », la fin du temps ne coupe plus l'exercice.

- **Fin du temps** : plus de nouvelle note, on finit celles à l'écran
- **Autres exercices** : inchangés, le Chrono aussi pour l'instant (choix de l'utilisateur)

## Journal

### 2026-12-29 17:59 · Fait

Dans « Notes qui défilent », on finit les notes à l'écran une fois le temps écoulé.

- **Fait** : plus de nouvelle note après la fin, « Finissez la portée » affiché, puis le bilan
- **Bilan** : les dernières notes comptent, et la durée est la durée réelle
- **À savoir** : ajouter TIMED à `FINISH_STAFF_MODES` ferait terminer sa page au Chrono aussi
- **Tests** : 517 passed, 6 skipped ; écran vérifié sur ordinateur
- **Reste** : essayer sur le téléphone ; la démo web coupe encore à la fin du temps

### 2026-12-29 17:57 · Pris (session dc1b598a)
