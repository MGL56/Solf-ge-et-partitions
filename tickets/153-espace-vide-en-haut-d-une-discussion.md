---
titre: Espace vide en haut d'une discussion
type: bug
statut: a-faire
session:
fichiers:
maj: 2027-01-01 17:17
---

# 153 · Espace vide en haut d'une discussion

**À faire** · bug · mis à jour le 2027-01-01 17:17

## Description

Dans une discussion ouverte, un vide sépare le titre de l'état « Claude a répondu ».

- **Cause probable** : le bloc ajouté en haut (self.header, TalksView) est vide et garde sa hauteur par défaut, 100 pixels
- **Piste** : lui donner height=0 à la création

## Journal
