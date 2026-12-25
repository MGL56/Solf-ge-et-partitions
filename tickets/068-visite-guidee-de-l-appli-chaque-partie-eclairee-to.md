---
titre: Visite guidée de l'appli : chaque partie éclairée tour à tour
type: evolution
statut: fait
session: 9c0c6359-5db5-510a-9a75-83f8084292f1
fichiers: main.py solfege/core/tour.py solfege/ui/tour.py solfege/ui/screens/home.py solfege/ui/screens/exercises.py solfege/ui/screens/library.py solfege/ui/screens/pieces.py solfege/ui/screens/score.py solfege/ui/screens/journey.py solfege/ui/screens/support.py tests/test_tour.py README.md
maj: 2026-12-25 18:29
---

# 068 · Visite guidée de l'appli : chaque partie éclairée tour à tour

**Fait** · évolution · mis à jour le 2026-12-25 18:29

## Description

Un didacticiel pour apprendre à utiliser l'appli, avec des explications.

- **Principe** : une partie de l'écran reste éclairée, le reste est assombri, une bulle explique à quoi elle sert
- **Accueil** : visite au premier lancement
- **Autres écrans** : quelques explications à la première ouverture
- **Libre** : on peut passer, revenir en arrière et tout revoir depuis Aide

## Journal

### 2026-12-25 18:29 · Note

Transition entre les étapes, à la demande de l'utilisateur.

- **Effet** : la lumière glisse et change de taille jusqu'à la partie suivante, l'écran défile avec elle, la bulle s'efface puis revient
- **Corrigé** : l'élan d'un défilement encore en cours pouvait décaler la partie éclairée
- **Réglages** : GLIDE_S, FADE_S et SLIDE dans solfege/ui/tour.py
- **Tests** : 365 passent, 2 ignorés ; visites rejouées en portrait, en paysage et sur petit écran

### 2026-12-25 18:23 · Note

La partie éclairée scintille, à la demande de l'utilisateur.

- **Effet** : halo doré qui respire lentement (1,8 s) et petites étincelles sur le contour, sans clignotement rapide
- **Réglages** : constantes en haut de solfege/ui/tour.py
- **Tests** : 365 passent, 2 ignorés

### 2026-12-25 18:19 · Fait

Visite guidée ajoutée : chaque partie est éclairée tour à tour et expliquée, le reste est assombri.

- **Accueil** : 9 ou 10 étapes au premier lancement de l'appli mise à jour
- **Autres écrans** : 2 à 4 étapes à la première ouverture de Mon parcours, Exercices, Mes partitions, une partition, Apprendre un morceau, le carnet d'un morceau
- **Passer** : arrête aussi les explications des autres écrans ; tout se relance depuis Aide
- **Textes** : dans solfege/core/tour.py ; un écran qui change doit garder à jour sa méthode tour_targets
- **Numéro** : 068, car 066 et 067 sont pris par des branches pas encore fusionnées
- **Tests** : 365 passent, 2 ignorés ; visites jouées en portrait, en paysage et sur petit écran, sur ordinateur
- **Reste** : essayer sur un vrai téléphone

### 2026-12-25 18:15 · Pris (session 9c0c6359)
