---
titre: Parcours de solfège en 100 niveaux
type: evolution
statut: fait
session: 97da51a4-a9ec-54dc-acc4-5210cbf74ccb
fichiers: solfege/core/course.py solfege/core/levels.py solfege/core/journey.py solfege/core/tour.py solfege/ui/screens/journey.py solfege/ui/screens/daily.py solfege/ui/screens/exercise.py solfege/ui/screens/results.py solfege/lang/en.json solfege/lang/de.json solfege/lang/it.json solfege/lang/es.json README.md tests/test_levels.py
maj: 2026-12-31 10:51
---

# 111 · Parcours de solfège en 100 niveaux

**Fait** · évolution · mis à jour le 2026-12-31 10:51

## Description

Demande de l'utilisateur : un parcours beaucoup plus progressif, avec une centaine de niveaux pour le solfège.

- **Solfège** : 100 petits niveaux, une seule chose à faire dans chacun, rangés en 10 parties.
- **Piano** : inchangé, 5 niveaux.
- **Déjà acquis** : gardé, personne ne recommence.

## Journal

### 2026-12-31 10:51 · Fait

Le parcours de solfège compte 100 petits niveaux, rangés en dix parties, avec une seule chose à faire dans chacun.

- **Contenu** : 18 leçons, une ou deux notes de plus à chaque fois (lecture, puis écriture), chronos, défilement, survie, tonalités, intervalles et accords. Voir solfege/core/course.py.
- **Allure** : vite et juste acquiert le niveau en une fois et saute les chronos plus lents ; juste mais lent, deux fois ; avec des erreurs, un exercice court d'abord.
- **Aller et venir** : toucher un niveau pour le faire, ou pour y reprendre le parcours.
- **Déjà acquis** : les cinq anciens niveaux sont convertis, rien n'est à refaire.
- **Annonces** : une fenêtre par partie terminée, pas à chaque niveau.
- **Séance du jour** : une fois commencée, ses exercices restants suivent le parcours.
- **Piano** : inchangé.
- **Tests** : 688 passés, 6 ignorés ; les 100 niveaux ouverts sur ordinateur, pas sur téléphone.
- **Reste** : captures du README et de la présentation, à la prochaine version.

### 2026-12-31 10:44 · Pris (session 97da51a4)
