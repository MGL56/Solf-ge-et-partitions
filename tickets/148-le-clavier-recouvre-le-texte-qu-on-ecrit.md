---
titre: Le clavier recouvre le texte qu'on écrit
type: bug
statut: fait
session: 9c2a3d9a-1dbb-5942-9727-45eec89ad0b5
fichiers: solfege/platform/keyboard.py solfege/core/keyboard_room.py solfege/ui/talks.py main.py tests/test_keyboard_room.py README.md
maj: 2027-01-01 16:58
---

# 148 · Le clavier recouvre le texte qu'on écrit

**Fait** · bug · mis à jour le 2027-01-01 16:58

## Description

Dans une discussion, le clavier cache la barre de réponse pendant qu'on écrit.

- **Vu par Maxime** : Pixel 9a, Android 17, discussion 14
- **Attendu** : le champ reste visible au-dessus du clavier

## Journal

### 2027-01-01 16:58 · Fait

La barre de réponse doit rester au-dessus du clavier.

- **Cause probable** : sur le Pixel de Maxime (Android 17), Android ne donne pas la hauteur du clavier à l'appli ; pas reproduit, faute de téléphone
- **Fait** : l'appli demande cette hauteur explicitement, la lit de deux façons, et l'estime si rien ne vient
- **Fait** : les messages envoyés en mode test disent « clavier 900 px, mesuré » ou « estimé », pour vérifier à distance
- **Vérifié** : les autres champs de texte sont déjà placés en haut de l'écran, rien à changer
- **Tests** : suite complète réussie, barre de réponse simulée sur ordinateur
- **Reste** : essayer sur le téléphone

### 2027-01-01 16:56 · Pris (session 9c2a3d9a)
