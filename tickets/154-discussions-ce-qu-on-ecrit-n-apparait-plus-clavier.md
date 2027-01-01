---
titre: Discussions : ce qu'on écrit n'apparaît plus, clavier ouvert
type: bug
statut: fait
session: 9c2a3d9a-1dbb-5942-9727-45eec89ad0b5
fichiers: solfege/core/keyboard_room.py solfege/platform/keyboard.py main.py tests/test_keyboard_room.py
maj: 2027-01-01 17:22
---

# 154 · Discussions : ce qu'on écrit n'apparaît plus, clavier ouvert

**Fait** · bug · mis à jour le 2027-01-01 17:22

## Description

Pendant l'écriture, le texte disparaît alors que le clavier reste affiché.

- **Vu par Maxime** : trois fois, à chaque fois avec le correcteur actif (versions b6523f1, dc7cbef, PR 127), jamais signalé sans lui
- **Indice** : la discussion 18 est arrivée sans texte, avec un clavier pourtant bien mesuré
- **Piste** : le correcteur redémarre le clavier ; Kivy le croit fermé un instant et désactive le champ
- **Fusion** : seulement après un essai sur le téléphone

## Journal

### 2027-01-01 17:22 · Fait

Un redémarrage du clavier ne désactive plus le champ où l'on écrit.

- **Cause probable** : le correcteur redémarre le clavier, et Kivy, qui le croit fermé un instant, désactive le champ ; le texte tapé est alors perdu
- **Reproduit** sur ordinateur, en simulant cet instant : « Claude » disparaît avant, reste après
- **Fait** : l'appli vérifie que le clavier est vraiment fermé avant de désactiver le champ
- **Fait** : les messages du mode test comptent ces fausses fermetures
- **Tests** : suite complète réussie
- **Reste** : essai sur le téléphone avant la fusion

### 2027-01-01 17:21 · Pris (session 9c2a3d9a)
