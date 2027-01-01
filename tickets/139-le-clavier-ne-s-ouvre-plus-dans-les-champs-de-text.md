---
titre: Le clavier ne s'ouvre plus dans les champs de texte
type: bug
statut: fait
session: 8c205273-8ac1-5cbb-ba1b-afaa57188a89
fichiers: solfege/ui/text_field.py tests/test_correction.py
maj: 2027-01-01 15:14
---

# 139 · Le clavier ne s'ouvre plus dans les champs de texte

**Fait** · bug · mis à jour le 2027-01-01 15:14

## Description

Depuis le correcteur orthographique (ticket 138), toucher un champ n'ouvre plus le clavier.

- **Touchés** : remarques, titres de partitions, noms de passages

## Journal

### 2027-01-01 15:14 · Fait

Le clavier s'ouvre à nouveau quand on touche un champ de texte.

- **Cause** : une méthode de TextField portait le même nom que celle de Kivy qui ouvre le clavier (`_on_focus`), et la remplaçait
- **Fait** : méthode renommée ; un test interdit désormais ces noms en double
- **Tests** : suite complète réussie ; panne reproduite puis corrigée avec de vrais champs Kivy
- **Reste** : essayer sur le téléphone, ouverture, correction et effacement

### 2027-01-01 15:13 · Pris (session 8c205273)
