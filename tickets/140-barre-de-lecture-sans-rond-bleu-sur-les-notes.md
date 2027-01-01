---
titre: Barre de lecture sans rond bleu sur les notes
type: bug
statut: fait
session: 77dd94e0-bcd0-5743-a9a6-fbc2e3e76416
fichiers: solfege/ui/score_view.py
maj: 2027-01-01 15:30
---

# 140 · Barre de lecture sans rond bleu sur les notes

**Fait** · bug · mis à jour le 2027-01-01 15:30

## Description

Remarque de Maxime, écran « passage » : le rond bleu au-dessus de la barre cache les notes.

- **Attendu** : les notes restent lisibles sous la barre, qui se déplace toujours avec le doigt

## Journal

### 2027-01-01 15:30 · Fait

Le rond bleu est retiré : plus rien ne cache les notes au-dessus de la barre.

- **Fait** : la barre garde son trait et son halo ; le halo s'élargit tant que le doigt la tient
- **Inchangé** : elle se déplace avec le doigt, dans un passage comme dans la partition entière
- **Tests** : suite complète réussie, gestes simulés sur ordinateur
- **Reste** : essayer sur le téléphone

### 2027-01-01 15:29 · Pris (session 77dd94e0)
