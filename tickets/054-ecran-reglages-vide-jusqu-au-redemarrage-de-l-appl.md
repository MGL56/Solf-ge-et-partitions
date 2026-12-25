---
titre: Écran Réglages vide jusqu'au redémarrage de l'appli
type: bug
statut: a-faire
session:
fichiers:
maj: 2026-12-24 18:21
---

# 054 · Écran Réglages vide jusqu'au redémarrage de l'appli

**À faire** · bug · mis à jour le 2026-12-24 18:21

## Description

Sur un téléphone, les Réglages n'affichaient que le titre et la barre de défilement. Fermer et rouvrir l'appli a suffi. Cause inconnue.

- **Constat** : la barre a la longueur attendue, donc le contenu est placé mais pas dessiné
- **Version probable** : main avec le mode test, sans code téléchargé (déduit de la longueur de la barre)
- **Écarté sur ordinateur** : mise en page, défilement et allers-retours rapides ne vident pas l'écran
- **À demander si ça revient** : la flèche de retour répond-elle, les autres écrans sont-ils vides, l'appli revenait-elle de l'arrière-plan

## Journal
