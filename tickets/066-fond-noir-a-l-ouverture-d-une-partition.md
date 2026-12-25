---
titre: Fond noir à l'ouverture d'une partition
type: bug
statut: fait
session: ea171e95-6615-501c-a3a0-c290d42661d2
fichiers: main.py
maj: 2026-12-25 18:15
---

# 066 · Fond noir à l'ouverture d'une partition

**Fait** · bug · mis à jour le 2026-12-25 18:15

## Description

En ouvrant une partition, le fond de l'écran devient noir un instant.

## Journal

### 2026-12-25 18:15 · Note

Vérifié sur 14 rubriques, aller et retour : jusqu'à 83 % de l'écran assombri avant, plus de fond noir après.

### 2026-12-25 15:30 · Fait

Le changement d'écran garde la couleur de fond de l'appli.

- **Cause** : la transition de Kivy se dessine sur du noir ; ouvrir une partition la figeait, le temps de graver la page
- **Tests** : 77 % de noir pendant l'ouverture avant, 0 % après (ordinateur) ; suite complète

### 2026-12-25 15:30 · Pris (session ea171e95)
