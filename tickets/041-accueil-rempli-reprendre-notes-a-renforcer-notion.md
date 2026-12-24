---
titre: Accueil rempli : reprendre, notes à renforcer, notion du jour
type: evolution
statut: fait
session: 7469fba8-db8e-5fe2-9932-cf61b9ad1dbc
fichiers: solfege/ui/screens/home.py solfege/ui/screens/daily.py solfege/ui/screens/exercise.py solfege/core/exercise.py solfege/core/mastery.py solfege/core/planning.py tests/test_core.py
maj: 2026-12-24 16:35
---

# 041 · Accueil rempli : reprendre, notes à renforcer, notion du jour

**Fait** · évolution · mis à jour le 2026-12-24 16:35

## Description

L'accueil laisse un quart de l'écran vide. La maquette C est retenue.

- **Reprendre** : le passage à travailler, sinon le niveau en cours du parcours des notes
- **Premier lancement** : les premières notes repères
- **À renforcer** : les notes les plus ratées, avec un exercice de 2 min
- **La notion du jour** : une leçon de la nouvelle partie théorie
- Les quatre rubriques deviennent des tuiles, tout tient sans défiler

## Journal

### 2026-12-24 16:35 · Note

Fusion avec la théorie (PR 14) : la notion du jour ouvre une vraie leçon, la tuile Aide-mémoire devient Théorie.

### 2026-12-24 16:32 · Fait

Nouvel accueil C, qui remplit l'écran et s'adapte au suivi.

- **Fait** : Reprendre (morceau, sinon niveau du parcours), Vos premières notes au premier lancement, À renforcer (exercice ciblé de 2 min), rubriques en tuiles
- **Fait** : les jours d'avant la première séance ne sont plus marqués manqués
- **Fait** : la ligne « x/5 séances, série » quitte l'accueil ; la série reste dans Planning
- **Notion du jour** : la carte apparaît dès que l'appli a lesson_of_the_day() et open_lesson(id), ajoutées par la partie théorie
- **Tests** : 211 tests OK ; touches simulées ; tient en 360×740 et 412×860, défile de 36 dp en 360×640
- **Reste** : essai sur téléphone

### 2026-12-24 16:29 · Pris (session 7469fba8)
