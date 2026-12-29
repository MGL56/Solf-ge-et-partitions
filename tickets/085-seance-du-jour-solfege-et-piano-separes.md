---
titre: Séance du jour : solfège et piano séparés
type: evolution
statut: fait
session: 8709429a-727d-5df9-9ccf-934a9d7cfd6f
fichiers: solfege/ui/screens/daily.py solfege/ui/screens/home.py
maj: 2026-12-29 13:26
---

# 085 · Séance du jour : solfège et piano séparés

**Fait** · évolution · mis à jour le 2026-12-29 13:26

## Description

Le bouton « Solfège » de l'accueil donne aussi accès au piano, ce qui est déroutant.

- **Boutons de l'accueil** : chacun ouvre seulement sa partie, sans onglets
- **À garder** : la durée de la partie et la coche une fois terminée

## Journal

### 2026-12-29 13:26 · Fait

Chaque bouton de l'accueil n'ouvre plus que sa partie de la séance.

- **Fait** : onglets retirés ; durée sous le titre ; coche dans « Séance terminée »
- **Inchangé** : onglets de « Mon parcours », partie « Au piano » des exercices de solfège
- **Tests** : 381 passed, 2 skipped ; écrans vérifiés sur ordinateur
- **Reste** : essayer sur le téléphone

### 2026-12-29 13:24 · Note

Onglets retirés de la séance du jour, en attente d'accord avant commit.

- **Fait** : « Séance de solfège » et « Séance de piano » séparées ; durée sous le titre ; coche dans « Séance terminée »
- **Fichiers** : aussi solfege/ui/widgets.py (coche des onglets, devenue inutile)
- **Inchangé** : « Mon parcours » garde ses onglets, « Exercices de solfège » garde « Au piano »
- **Tests** : 381 passed, 2 skipped in 35.65s ; écrans vérifiés sur ordinateur
- **Reste** : accord de l'utilisateur, essai sur le téléphone

### 2026-12-29 13:22 · Pris (session 8709429a)
