---
titre: Bouton de remarque : capture noire sur téléphone
type: bug
statut: fait
session: c81e358c-6ccc-56b1-b157-5af846a28745
fichiers: solfege/ui/feedback.py
maj: 2027-01-01 14:39
---

# 135 · Bouton de remarque : capture noire sur téléphone

**Fait** · bug · mis à jour le 2027-01-01 14:39

## Description

Sur le téléphone de Maxime (Pixel 9a, Android 17), la capture jointe à une remarque est entièrement noire.

- **Attendu** : l'image montre l'écran, comme sur ordinateur
- **Piste** : la lecture directe de l'écran en RGB (Window.screenshot), que les téléphones ne garantissent pas ; le texte ajouté au-dessus, lui, sort bien

## Journal

### 2027-01-01 14:39 · Fait

La capture d'une remarque est redessinée dans une image à part, au lieu de relire l'écran du téléphone.

- **Cause probable** : l'écran était relu en RGB, que les téléphones ne garantissent pas ; non reproduit sur ordinateur
- **Fait** : même méthode que le texte ajouté au-dessus de l'image, qui sortait bien sur le téléphone
- **Tests** : suite complète réussie ; sur ordinateur, image identique au pixel près à l'ancienne
- **Reste** : vérifier sur le téléphone, et envoyer deux remarques d'un coup

### 2027-01-01 14:39 · Pris (session c81e358c)
