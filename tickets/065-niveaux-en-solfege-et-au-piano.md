---
titre: Niveaux en solfège et au piano
type: evolution
statut: fait
session: 97da51a4-a9ec-54dc-acc4-5210cbf74ccb
fichiers: solfege/core/levels.py solfege/core/daily.py solfege/ui/screens/journey.py solfege/ui/screens/daily.py solfege/ui/screens/home.py solfege/ui/screens/results.py main.py tests/test_levels.py
maj: 2026-12-25 16:48
---

# 065 · Niveaux en solfège et au piano

**Fait** · évolution · mis à jour le 2026-12-25 16:48

## Description

Un niveau en solfège et un niveau au piano, avec ce qu'il reste à faire pour passer au suivant.

## Journal

### 2026-12-25 16:48 · Fait

« Mon parcours » : un niveau en solfège et un au piano, avec la prochaine étape de chacun.

- **Fait** : allure réglée sur les résultats, test pour passer ce qu'on sait, séance du jour en deux parties, sans l'oreille.
- **Tests** : 360 passent ; pas essayé sur téléphone.
- **Reste** : échauffement et rythme à revoir, proposition faite à l'utilisateur.

### 2026-12-25 15:33 · Note

Parcours adaptatif codé, pas encore committé.

- **Fait** : « Mon parcours », séance du jour en deux parties, étapes sautées ou reprises selon les résultats, sans l'oreille.
- **Tests** : 360 passent ; écrans parcourus sur ordinateur, pas sur téléphone.
- **Reste** : accord pour committer, puis échauffement et rythme à revoir.

### 2026-12-25 15:30 · Note

Retours de l'utilisateur.

- **Oreille** : trop difficile, elle sort du parcours et des séances du jour ; elle reste dans « Exercices de solfège ».
- **Échauffement et rythme** : à revoir. Proposition à faire valider avant de coder.

### 2026-12-25 15:27 · Note

Séance du jour en deux parties, solfège et piano, chacune avec sa durée et lançable seule (demande de l'utilisateur).

### 2026-12-25 15:25 · Pris (session 97da51a4)

### 2026-12-25 15:24 · Note

Branche piano : pas de programme par date.

- **Décision de l'utilisateur** : on ne prévoit pas à l'avance quel jour travailler main gauche ou main droite.
- **Parcours** : il conseille seulement la prochaine étape, selon ce qui est réussi.

### 2026-12-25 15:16 · Rendu, à continuer

Maquette prête, en attente de l'avis de l'utilisateur.

- **Fait** : `core/levels.py` (mesure des niveaux), parcours « Apprendre les notes » renommé en étapes, maquette.
- **Reste** : écran « Mon parcours », règle vite et juste, séance du jour, tests.

### 2026-12-25 15:15 · Note

Décision de l'utilisateur : une section à part, avec un parcours adaptatif.

- **Adaptatif** : on avance plus vite quand les exercices sont faits vite et juste.
- **Base** : `core/levels.py` mesure les niveaux sur ce que l'appli enregistre déjà.
- **Reste** : maquette à valider avant de coder l'enchaînement des étapes.

### 2026-12-25 15:13 · Pris (session 97da51a4)
