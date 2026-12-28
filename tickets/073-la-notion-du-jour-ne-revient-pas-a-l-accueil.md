---
titre: La notion du jour ne revient pas à l'accueil
type: bug
statut: fait
session: retour-notion
fichiers: main.py
maj: 2026-12-26 17:01
---

# 073 · La notion du jour ne revient pas à l'accueil

**Fait** · bug · mis à jour le 2026-12-26 17:01

## Description

Depuis l'accueil, ouvrir « La notion du jour » puis faire « précédent » amène à la liste des leçons, pas à l'accueil.

- **Attendu** : retour à l'accueil, avec le bouton du téléphone comme avec la flèche de l'appli
- **Inchangé** : une leçon ouverte depuis la Théorie, le parcours ou la séance du jour y ramène

## Journal

### 2026-12-26 17:01 · Fait

Depuis l'accueil, « La notion du jour » puis « précédent » ramène à l'accueil.

- **Fait** : l'historique n'insère plus la liste des leçons quand on ne vient pas de la Théorie
- **Fait** : pareil après les questions, ou en passant à la leçon suivante
- **Inchangé** : depuis la Théorie, le parcours ou la séance du jour, le retour y ramène
- **Tests** : 377 réussis, 2 ignorés ; 6 trajets vérifiés dans l'appli sur ordinateur, touche retour et retour de l'appli
- **Reste** : essayer sur le téléphone

### 2026-12-26 17:00 · Pris (session retour-n)
