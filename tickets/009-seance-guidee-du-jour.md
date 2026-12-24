---
titre: Séance guidée du jour
type: evolution
statut: fait
session: fcea947d-bc51-456e-be05-fdc0fc1c1ee6
fichiers: solfege/core/daily.py solfege/ui/screens/daily.py solfege/ui/screens/results.py solfege/ui/screens/rhythm.py solfege/ui/screens/exercise.py
maj: 2026-12-22 14:43
---

# 009 · Séance guidée du jour

**Fait** · évolution · mis à jour le 2026-12-22 14:43

## Description

Séance d'environ 15 minutes composée automatiquement :

1. échauffement (gamme) ;
2. notes faibles ;
3. rythme ;
4. passage à travailler.

## Journal

### 2026-12-22 14:43 · Fait

Séance guidée de 10 à 30 min.

- **Code** : `core/daily.py`, `screens/daily.py`.
- **Accès** : bouton sur l'accueil, enchaînement depuis les résultats.
- **Tests** : 156 OK (`tests/test_practice.py`), parcours complet vérifié dans l'appli sous Xvfb, portrait et paysage.
- **Non fait** : essai sur téléphone, commit.

### 2026-12-22 14:43 · Note

Fonctionnement à connaître avant de modifier la séance :

- L'étape en cours est `app.daily_index` ; elle est remise à `None` par l'accueil et l'écran daily.
- `mark_done` est appelé par `main._save_session`.
- La clé `'guided'` de `config_rhythm` évite d'écraser les réglages de rythme de l'utilisateur.

### 2026-12-22 14:35 · Pris (session fcea947d)
