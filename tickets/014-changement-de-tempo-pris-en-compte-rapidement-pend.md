---
titre: Changement de tempo pris en compte rapidement pendant la lecture d'une partition
type: bug
statut: a-faire
session:
fichiers: solfege/ui/player.py solfege/ui/screens/score.py solfege/core/stretch.py solfege/platform/media.py tests/test_scores.py
maj: 2026-12-22 14:57
---

# 014 · Changement de tempo pris en compte rapidement pendant la lecture d'une partition

**À faire** · bug · mis à jour le 2026-12-22 14:57

## Description

Pendant la lecture d'une partition, changer le tempo met très longtemps à réagir (attente du rendu MuseScore).

**Attendu** : le nouveau tempo s'applique au plus tard à la mesure suivante.

## Journal

### 2026-12-22 14:57 · Rendu, à continuer

Code terminé, à vérifier sur téléphone.

- Tempo appliqué immédiatement par étirement local.
- Rendu serveur adopté à la pause suivante.
- Résonance finale à vitesse normale.
- **Tests** : 160 OK + essai dans l'appli sur ordinateur (vitesses mesurées conformes, environ 0,3 s après le changement).
- **Reste** : vérifier sur téléphone le moteur MediaPlayer (`AndroidMedia` dans `platform/media.py`), jamais exécuté, puis clore.

### 2026-12-22 14:56 · Note

Son étiré localement ; le rendu serveur n'est adopté qu'à la pause suivante.

- **Android** : MediaPlayer (`platform/media.py`).
- **Ordinateur** : `core/stretch.py` + SDL, SDL_mixer en secours.
- `README.md` modifié aussi.

### 2026-12-22 14:54 · Pris (session 3e16b186)
