---
titre: Espace vide en haut d'une discussion
type: bug
statut: fait
session: 9c2a3d9a-1dbb-5942-9727-45eec89ad0b5
fichiers: solfege/ui/talks.py
maj: 2027-01-01 17:19
---

# 153 · Espace vide en haut d'une discussion

**Fait** · bug · mis à jour le 2027-01-01 17:19

## Description

Dans une discussion ouverte, un vide sépare le titre de l'état « Claude a répondu ».

- **Cause probable** : le bloc ajouté en haut (self.header, TalksView) est vide et garde sa hauteur par défaut, 100 pixels
- **Piste** : lui donner height=0 à la création

## Journal

### 2027-01-01 17:19 · Fait

Le vide sous le titre disparaît avec le ticket 151.

- **Cause** : bloc du haut vide, gardant sa hauteur par défaut, 100 pixels
- **Fait** : bloc supprimé, la barre du nouveau message étant revenue en bas
- **Tests** : suite complète réussie, discussion affichée sur ordinateur sans vide

### 2027-01-01 17:19 · Pris (session 9c2a3d9a)
