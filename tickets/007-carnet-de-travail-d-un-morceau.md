---
titre: Carnet de travail d'un morceau
type: evolution
statut: fait
session: fcea947d-bc51-456e-be05-fdc0fc1c1ee6
fichiers: main.py solfege/core/storage.py solfege/core/pieces.py solfege/core/review.py solfege/ui/screens/pieces.py solfege/ui/screens/score.py solfege/ui/screens/home.py solfege/ui/screens/stats.py README.md
maj: 2026-12-22 14:43
---

# 007 · Carnet de travail d'un morceau

**Fait** · évolution · mis à jour le 2026-12-22 14:43

## Description

Découper une partition importée en passages. Chaque passage a :

- un état : à déchiffrer, mains séparées, mains ensemble, au tempo ;
- le tempo atteint ;
- une date de révision.

## Journal

### 2026-12-22 14:43 · Fait

Carnet de travail en place, accessible depuis l'accueil et le menu ••• d'une partition.

- `core/pieces.py`.
- `core/practice.py` : révision espacée, minuteur (remplace `review.py` prévu).
- `ui/practice.py` : base des écrans de travail.
- `screens/pieces.py`.
- Tables `pieces`, `passages`, `passage_log`.
- **Tests** : 156 OK (`tests/test_practice.py`), parcours complet vérifié dans l'appli sous Xvfb, portrait et paysage.
- **Non fait** : essai sur téléphone, commit.

### 2026-12-22 14:35 · Pris (session fcea947d)
