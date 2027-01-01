---
titre: Nouveau message à Claude : le clavier recouvre encore le texte
type: bug
statut: fait
session: 9c2a3d9a-1dbb-5942-9727-45eec89ad0b5
fichiers: solfege/core/keyboard_room.py solfege/platform/keyboard.py solfege/ui/talks.py tests/test_keyboard_room.py
maj: 2027-01-01 17:08
---

# 150 · Nouveau message à Claude : le clavier recouvre encore le texte

**Fait** · bug · mis à jour le 2027-01-01 17:08

## Description

Sous la liste des discussions, le clavier cache le nouveau message pendant qu'on l'écrit.

- **Vu par Maxime** : Pixel 9a, version dc7cbef, après le ticket 148
- **Relevé sur son téléphone** : clavier de 894 px, bien mesuré
- **Attendu** : un champ que le clavier ne peut pas recouvrir

## Journal

### 2027-01-01 17:08 · Fait

Le nouveau message s'écrit en haut de la liste, hors de portée du clavier.

- **Constat** : le Pixel de Maxime donne bien la hauteur (894 px), mais le texte reste caché ; cause non trouvée
- **Fait** : champ du nouveau message sous le titre, au-dessus des discussions
- **Fait** : barre de réponse relevée tant qu'on écrit, même si Android répond soudain zéro
- **Fait** : les messages du mode test donnent toutes les mesures d'Android
- **Tests** : suite complète réussie, écran simulé sur ordinateur
- **Reste** : essayer sur le téléphone, surtout la réponse dans une discussion

### 2027-01-01 17:07 · Pris (session 9c2a3d9a)
