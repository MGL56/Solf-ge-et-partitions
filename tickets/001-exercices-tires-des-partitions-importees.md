---
titre: Exercices tirés des partitions importées
type: evolution
statut: fait
session: 3cb2502e-1b77-4dd0-9bcd-2ae1cbd30d48
fichiers: solfege/ui/screens/setup.py solfege/core/score_drill.py README.md tests/test_score_drill.py
maj: 2026-12-22 14:31
---

# 001 · Exercices tirés des partitions importées

**Fait** · évolution · mis à jour le 2026-12-22 14:31

## Description

Point 6 de la feuille de route.

- Du code existe déjà : `solfege/core/score_drill.py` (utilisé par les écrans exercise et score) et `tests/test_score_drill.py`.
- Vérifier ce qui reste avant de continuer.

## Journal

### 2026-12-22 14:31 · Fait

Choix « Notes : Au hasard / D'une partition » dans la configuration des exercices de lecture (`setup.py`).

- **Affiché** : liste des morceaux prêts, ordre, résumé (notes lisibles, clés, armure).
- **Ordre** : au hasard / main droite / main gauche selon les mains présentes (`available_orders` dans `score_drill.py`).
- **Masqué**, car ce sont ceux du morceau : clé, étendue, armure et points faibles.
- **Présélection** : dernier morceau travaillé (kv `last_drill_score`) ou le plus récent.
- Le raccourci du menu ••• de la partition reste.
- **Tests** : 95 passés (+1 test `available_orders`), captures vérifiées (configuration et exercice lancé).

### 2026-12-22 14:29 · Note

Demande de l'utilisateur : l'entraînement sur une partition est dur à trouver (menu ••• de la partition).

- On ajoute le choix « Notes : au hasard / d'une partition » dans la configuration des exercices de lecture.

### 2026-12-22 14:29 · Pris (session 3cb2502e)
