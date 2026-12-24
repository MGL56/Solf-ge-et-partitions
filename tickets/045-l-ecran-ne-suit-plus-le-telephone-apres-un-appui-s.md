---
titre: L'écran ne suit plus le téléphone après un appui sur l'icône
type: bug
statut: fait
session: icones-textes
fichiers: solfege/platform/display.py solfege/core/rotation.py tests/test_rotation.py README.md main.py
maj: 2026-12-24 17:04
---

# 045 · L'écran ne suit plus le téléphone après un appui sur l'icône

**Fait** · bug · mis à jour le 2026-12-24 17:04

## Description

Après un appui sur l'icône « tourner l'écran », l'orientation reste imposée jusqu'à la sortie de l'exercice.

- **Attendu** : tourner le téléphone suffit toujours, l'icône n'est qu'un moyen de plus
- **Rotation bloquée dans Android** : l'icône reste le seul moyen de tourner l'écran

## Journal

### 2026-12-24 17:04 · Fait

Après un appui sur l'icône, l'écran suit de nouveau le téléphone dès qu'on le tourne dans le sens choisi.

- **Fait** : l'accéléromètre signale que le téléphone est tourné, puis la rotation automatique reprend
- **Rotation bloquée dans Android** : l'orientation choisie reste jusqu'à la sortie de l'exercice
- **Tests** : 296 tests passent, 4 ignorés ; enchaînement simulé avec un faux Android
- **Reste** : essayer sur le téléphone

### 2026-12-24 17:04 · Pris (session icones-t)
