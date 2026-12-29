---
titre: Réglages communs à tous les exercices, en haut à droite
type: evolution
statut: fait
session: 0c8bab37-d546-505b-8233-a617fec16a7c
fichiers: main.py solfege/core/exercise.py solfege/core/common_options.py solfege/core/tour.py solfege/ui/widgets.py solfege/ui/screens/setup.py solfege/ui/screens/exercises.py solfege/ui/screens/exercise_options.py solfege/ui/screens/daily.py README.md
maj: 2026-12-29 17:51
---

# 097 · Réglages communs à tous les exercices, en haut à droite

**Fait** · évolution · mis à jour le 2026-12-29 17:51

## Description

Un bouton réglages sur l'écran où l'on choisit un exercice de solfège, pour tout ce qui vaut pour tous les exercices.

- **Communs** : réponse au piano, partition, contenu à lire, armure, altérations, notes par page, points faibles
- **Dans l'exercice** : seulement ce qui lui est propre
- **À garder** : les réglages déjà enregistrés sur le téléphone

## Journal

### 2026-12-29 17:51 · Fait

L'engrenage en haut à droite des exercices de solfège règle les quatre exercices d'un coup.

- **Communs** : réponse au piano, notes au hasard ou d'une partition, contenu à lire, armure, altérations, notes par page, points faibles
- **Dans l'exercice** : clé, étendue, durée, nombre de notes ou tempo ; Survie garde ses « Paramètres avancés » (temps par note, vies, accélération)
- **Rappel** : une ligne dans l'exercice montre les réglages communs changés, et les ouvre
- **Réglages déjà enregistrés** : au premier lancement, ceux du dernier exercice joué deviennent communs
- **Notes par page** : commun, mais sans effet sur les notes qui défilent
- **Visite guidée** : une étape présente l'engrenage
- **Tests** : 515 réussis, 6 ignorés ; parcours essayé à l'écran en clair, en sombre et sur écran étroit
- **Reste** : présentation et démo web à mettre à jour au prochain APK

### 2026-12-29 17:49 · Pris (session 0c8bab37)
