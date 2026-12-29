---
titre: Mode test : branches numérotées et triées
type: evolution
statut: fait
session: 19afcdf7-7510-5067-a3af-0e947ec31f2b
fichiers: solfege/core/dev_code.py solfege/ui/dev_card.py tests/test_dev_code.py README.md
maj: 2026-12-29 12:54
---

# 082 · Mode test : branches numérotées et triées

**Fait** · évolution · mis à jour le 2026-12-29 12:54

## Description

Dans Réglages > Mode test, reconnaître une branche à son numéro et à son nom au lieu d'un identifiant illisible.

- **Affichage** : « n° 50 · Trois couleurs, chacune avec un rôle »
- **Ordre** : main, puis les numéros du plus récent au plus ancien
- **Numéro** : celui de la pull request sur GitHub

## Journal

### 2026-12-29 12:54 · Fait

La liste des branches du mode test montre le numéro et le titre de la pull request.

- **Fait** : « n° 50 · Trois couleurs, chacune avec un rôle », aussi dans la carte et le code utilisé
- **Fait** : ordre main, branches sans pull request, puis numéros du plus récent au plus ancien ; fusionnées et fermées signalées
- **Tests** : 377 passed, 6 skipped in 26.61s ; écrans contrôlés sur ordinateur avec les vraies branches ; tests du serveur de partitions non lancés
- **À savoir** : ticket numéroté 082, car 080 et 081 sont pris par les pull requests 49 et 50
- **Reste** : essai sur téléphone

### 2026-12-29 12:53 · Pris (session 19afcdf7)
