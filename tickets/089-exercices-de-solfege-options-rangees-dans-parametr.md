---
titre: Exercices de solfège : options rangées dans « Paramètres avancés »
type: evolution
statut: fait
session: 0c8bab37-d546-505b-8233-a617fec16a7c
fichiers: solfege/core/exercise.py solfege/ui/widgets.py solfege/ui/screens/setup.py tests/test_core.py README.md
maj: 2026-12-29 15:46
---

# 089 · Exercices de solfège : options rangées dans « Paramètres avancés »

**Fait** · évolution · mis à jour le 2026-12-29 15:46

## Description

Avant un exercice, ne montrer que l'essentiel ; le reste se déplie.

- **Visible** : clé, étendue, et le réglage propre à l'exercice (durée, nombre de notes, tempo)
- **Paramètres avancés** : réponse au piano, partition, accords, armure, altérations, notes par page, vies...
- **Replié** : les options déjà changées restent écrites en une ligne

## Journal

### 2026-12-29 15:46 · Fait

Avant un exercice, seul l'essentiel est affiché ; le reste se déplie dans « Paramètres avancés ».

- **Visible** : clé, étendue, et durée, nombre de notes ou tempo selon l'exercice
- **Replié** : une ligne rappelle les options changées (« Accords · Ré majeur · 5 notes par page »)
- **Partition choisie** : son titre reste visible à la place de la clé
- **Tests** : suite complète et essai à l'écran des quatre exercices, en lecture, et de Survie en écriture
- **Reste** : présentation et démo web à mettre à jour au prochain APK

### 2026-12-29 15:44 · Pris (session 0c8bab37)
