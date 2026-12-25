---
titre: Séparer les morceaux fournis et les partitions importées
type: evolution
statut: fait
session: 6ca70d04-5dab-5cc3-ac20-d75fbc568ad0
fichiers: solfege/core/library.py solfege/core/catalogue.py solfege/core/storage.py solfege/ui/screens/library.py solfege/ui/screens/catalogue.py solfege/ui/screens/pieces.py solfege/ui/screens/setup.py solfege/ui/screens/score.py main.py README.md tests/test_catalogue.py
maj: 2026-12-25 10:31
---

# 060 · Séparer les morceaux fournis et les partitions importées

**Fait** · évolution · mis à jour le 2026-12-25 10:31

## Description

Les partitions livrées avec l'appli ne doivent plus se mélanger avec celles que l'utilisateur importe.

- **Mes partitions** : seulement les imports et les copies faites par l'utilisateur
- **Morceaux à apprendre** : les 29 morceaux et la partition d'exemple
- **Apprendre un morceau, exercice de lecture** : deux rubriques séparées
- **Existant** : les partitions déjà ouvertes sont rangées toutes seules

## Journal

### 2026-12-25 10:31 · Fait

Les morceaux fournis et les partitions importées sont maintenant dans des listes séparées.

- **Fait** : « Mes partitions » ne montre que les imports et les copies de l'utilisateur
- **Fait** : la partition d'exemple passe dans « Morceaux à apprendre »
- **Fait** : deux rubriques dans « Apprendre un morceau » et dans l'exercice de lecture
- **Fait** : la colonne `origin` de `scores` retient l'origine ; les partitions déjà présentes sont rangées une fois, au démarrage
- **Corrigé au passage** : une partition importée après la suppression d'un morceau fourni pouvait être prise pour ce morceau
- **Choix** : « Mes morceaux » (ceux en cours d'apprentissage) reste une seule liste
- **Tests** : suite complète, 319 réussis ; captures des 4 écrans relues

### 2026-12-25 10:29 · Pris (session 6ca70d04)
