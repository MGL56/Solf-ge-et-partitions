---
titre: Correcteur qui propose des mots sans rien remplacer
type: evolution
statut: fait
session: 8c205273-8ac1-5cbb-ba1b-afaa57188a89
fichiers: solfege/core/correction.py solfege/platform/keyboard.py solfege/ui/text_field.py tests/test_correction.py
maj: 2027-01-01 17:16
---

# 151 · Correcteur qui propose des mots sans rien remplacer

**Fait** · évolution · mis à jour le 2027-01-01 17:16

## Description

Le clavier propose des mots au-dessus des touches, et n'en change un que si on touche une proposition.

- **Suite** du ticket 149, qui a coupé le correcteur
- **Fusion** seulement après un essai sur le téléphone

## Journal

### 2027-01-01 17:16 · Fait

Le clavier propose des mots au-dessus des touches, sans rien remplacer seul.

- **Fait** : l'appli ne demande plus la correction automatique, seulement des suggestions et une majuscule en début de phrase
- **Aussi** : le clavier reste juste après un retour à la ligne, un collage ou un déplacement du curseur
- **Limite** : les fautes ne sont pas soulignées, car le clavier ne dessine pas le texte de l'appli
- **En cas de gêne** : `ENABLED = False` dans solfege/core/correction.py coupe tout
- **Tests** : suite complète réussie ; clavier simulé sur de vrais champs Kivy
- **Reste** : essai sur le téléphone avant la fusion ; un clavier peut ignorer ce réglage

### 2027-01-01 17:15 · Pris (session 8c205273)
