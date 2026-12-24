---
titre: Corriger une partition importée (ou sa copie)
type: evolution
statut: fait
session: 7e645df7-dceb-48ad-b84e-2befd450b51f
fichiers: solfege/core/score_edit.py solfege/core/library.py solfege/ui/score_view.py solfege/ui/screens/score.py tests/test_score_edit.py README.md
maj: 2026-12-22 15:48
---

# 020 · Corriger une partition importée (ou sa copie)

**Fait** · évolution · mis à jour le 2026-12-22 15:48

## Description

Corriger dans l'appli les erreurs de reconnaissance d'une partition scannée, sur l'original ou sur une copie.

- **Copie** : dupliquer une partition de la bibliothèque
- **Correction** : toucher une note, changer sa hauteur ou son altération, la supprimer
- **Sécurité** : pouvoir annuler et revenir à la version d'origine
- **Voir aussi** : ticket 019 (éditeur), dont ceci est la première étape

## Journal

### 2026-12-22 15:48 · Fait

Les notes d'une partition se corrigent dans l'appli, sur l'original ou sur une copie.

- **Fait** : monter, descendre, bémol / bécarre / dièse, supprimer, compléter un accord, note à la place d'un silence, annuler
- **Fait** : « Faire une copie », « Enregistrer dans une copie », « Revenir à la version d'origine » (son compris)
- **À savoir** : corriger retire le son et le .mscz, refaits par le serveur ; un rendu en cours pendant la correction est recommencé
- **Aussi modifié** : solfege/ui/widgets.py, les fenêtres trop hautes défilent (menu en paysage)
- **Tests** : 179 tests OK, parcours complet dans l'appli en portrait et en paysage sur ordinateur
- **Reste** : essai sur téléphone et avec le vrai serveur
- **Reste** : durées non modifiables, voir ticket 019

### 2026-12-22 15:45 · Note

Fichiers touchés en plus de la liste.

- **Aussi modifiés** : solfege/core/musicxml.py, solfege/core/engrave.py, main.py (petites retouches)
- **Périmètre** : hauteur, altération, suppression, note ajoutée, silence remplacé ; les durées restent au ticket 019

### 2026-12-22 15:43 · Pris (session 7e645df7)
