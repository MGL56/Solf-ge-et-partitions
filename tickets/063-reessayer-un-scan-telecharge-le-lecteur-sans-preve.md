---
titre: Réessayer un scan télécharge le lecteur sans prévenir
type: bug
statut: fait
session: ea171e95-6615-501c-a3a0-c290d42661d2
fichiers: solfege/ui/screens/library.py
maj: 2026-12-25 13:13
---

# 063 · Réessayer un scan télécharge le lecteur sans prévenir

**Fait** · bug · mis à jour le 2026-12-25 13:13

## Description

Le premier scan annonce 156 Mo à télécharger, mais « Réessayer » sur un scan en échec lance ce téléchargement sans rien dire.

- **Attendu** : même annonce qu'au premier scan, avec « Annuler »

## Journal

### 2026-12-25 13:13 · Fait

« Réessayer » annonce le téléchargement du lecteur, comme au premier scan.

- **Fait** : rien ne démarre avant « Continuer » ; « Annuler » laisse le scan en échec
- **Tests** : suite complète, parcours vérifié sur ordinateur

### 2026-12-25 13:13 · Pris (session ea171e95)
