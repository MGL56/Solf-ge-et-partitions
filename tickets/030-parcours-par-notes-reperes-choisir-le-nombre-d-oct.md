---
titre: Parcours par notes repères : choisir le nombre d'octaves
type: evolution
statut: fait
session: 5a046e73-b74d-5bb0-b8a7-8f38b4ab0723
fichiers: solfege/core/path.py solfege/ui/screens/path.py solfege/ui/screens/exercise.py solfege/ui/screens/results.py main.py tests/test_path.py README.md
maj: 2026-12-24 12:11
---

# 030 · Parcours par notes repères : choisir le nombre d'octaves

**Fait** · évolution · mis à jour le 2026-12-24 12:11

## Description

Choisir l'étendue travaillée (1, 2 ou 3 octaves) dans le parcours, en lecture comme en écriture.

- **Étendue** : sélecteur en haut de l'écran du parcours, 2 octaves par défaut (comportement actuel)
- **Niveaux** : adaptés à l'étendue (portée seule, 2 ou 3 lignes supplémentaires)
- **Progression** : gardée par étendue, sans refaire ce qui est déjà acquis dans une autre
- **Hors périmètre** : parcours à l'oreille

## Journal

### 2026-12-24 12:11 · Fait

Le parcours se travaille sur 1, 2 ou 3 octaves, au choix, en lecture et en écriture.

- **Fait** : sélecteur « Étendue » en haut du parcours, mémorisé séparément pour lecture et écriture.
- **Fait** : 5, 7 ou 11 niveaux par clé ; indices limités à la portée sur 1 octave.
- **Fait** : progression par étendue ; ce qui est acquis dans une étendue compte dans les autres.
- **Tests** : 201 tests lancés (197 OK, 4 ignorés), séances jouées sous Xvfb pour les 3 étendues.
- **Reste** : essayer sur téléphone.

### 2026-12-24 12:08 · Pris (session 5a046e73)
