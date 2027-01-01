---
titre: Nouveau message à Claude : barre en bas, au-dessus du clavier
type: evolution
statut: fait
session: 9c2a3d9a-1dbb-5942-9727-45eec89ad0b5
fichiers: solfege/ui/talks.py solfege/ui/feedback.py solfege/platform/keyboard.py solfege/core/keyboard_room.py tests/test_keyboard_room.py README.md
maj: 2027-01-01 17:15
---

# 151 · Nouveau message à Claude : barre en bas, au-dessus du clavier

**Fait** · évolution · mis à jour le 2027-01-01 17:15

## Description

Maxime veut la barre du nouveau message en bas de la liste, comme dans une messagerie.

- **Mesures de son Pixel** : clavier de 984 px, fenêtre de 2424 px, zone visible jusqu'à 1440 : justes
- **Attendu** : en bas, et au-dessus du clavier tant qu'il est affiché

## Journal

### 2027-01-01 17:15 · Fait

La barre du nouveau message revient en bas de la liste, comme dans l'onglet Code de l'appli Claude.

- **Fait** : barre sous les discussions ; envoyer ouvre la nouvelle discussion
- **Fait** : elle reste au-dessus du clavier tant qu'Android le dit affiché, même si le champ n'est plus actif
- **Cause possible** : le correcteur, retiré depuis, pouvait désactiver le champ sans fermer le clavier ; pas vérifié
- **Tests** : suite complète réussie, écran simulé avec la hauteur relevée sur le Pixel
- **Reste** : essayer sur le téléphone

### 2027-01-01 17:15 · Pris (session 9c2a3d9a)
