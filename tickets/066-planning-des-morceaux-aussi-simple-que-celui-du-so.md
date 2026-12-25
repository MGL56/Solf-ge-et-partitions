---
titre: Planning des morceaux aussi simple que celui du solfège
type: evolution
statut: fait
session: 029200b2-b4bc-5da2-9f09-32ad072c0e2b
fichiers: solfege/ui/screens/plan.py solfege/core/pieces.py solfege/core/planning.py tests/test_planning.py README.md
maj: 2026-12-25 15:25
---

# 066 · Planning des morceaux aussi simple que celui du solfège

**Fait** · évolution · mis à jour le 2026-12-25 15:25

## Description

Prévoir quelle main travailler tel jour est trop difficile : le programme des séances disparaît.

- **Même écran** : jours, heure, objectif, rappel et assiduité, comme pour le solfège.

## Journal

### 2026-12-25 15:25 · Fait

Le programme des prochaines séances est retiré ; les deux onglets du Planning ont le même écran.

- **Code retiré** : `programme` et `passages_per_session` (`core/pieces.py`), `next_days` (`core/planning.py`).
- **Gardé** : « Supprimer ce planning » pour les morceaux, car ce planning est facultatif.
- **Vérifié** : le rappel n'annonce que l'objectif en minutes ; l'accueil ne propose que le passage à reprendre maintenant.
- **Tests** : suite complète, parcours vérifié sous Xvfb.
- **Reste** : essai sur téléphone ; capture du README et de la présentation à refaire.

### 2026-12-25 15:25 · Pris (session 029200b2)
