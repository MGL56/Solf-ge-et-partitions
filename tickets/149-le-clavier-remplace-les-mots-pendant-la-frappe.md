---
titre: Le clavier remplace les mots pendant la frappe
type: bug
statut: fait
session: 8c205273-8ac1-5cbb-ba1b-afaa57188a89
fichiers: solfege/core/correction.py solfege/ui/text_field.py tests/test_correction.py
maj: 2027-01-01 17:06
---

# 149 · Le clavier remplace les mots pendant la frappe

**Fait** · bug · mis à jour le 2027-01-01 17:06

## Description

Le correcteur change tout un mot pour un autre pendant qu'on écrit : on ne peut plus écrire ce qu'on veut.

- **D'abord** : arrêter tout remplacement automatique
- **Ensuite** : proposer des mots sans rien remplacer, après un essai sur le téléphone

## Journal

### 2027-01-01 17:06 · Fait

Le correcteur est coupé : le clavier n'écrit plus que ce qu'on tape, comme avant le ticket 138.

- **Cause probable** : l'appli demandait elle-même la correction automatique (`AUTO_CORRECT`), que le clavier applique à chaque espace
- **Fait** : `ENABLED = False` dans solfege/core/correction.py, pour tous les champs, discussions comprises
- **Tests** : suite complète réussie ; aucun réglage de correction envoyé au clavier, avec de vrais champs Kivy
- **Reste** : version qui propose des mots sans rien remplacer, à essayer sur un téléphone avant toute fusion

### 2027-01-01 17:05 · Pris (session 8c205273)
