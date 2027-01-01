---
titre: Remettre le compte à rebours pour jouer un morceau entier
type: evolution
statut: fait
session: c27ad38b-e492-5b5c-a978-484e339580e6
fichiers: solfege/ui/play_along.py solfege/ui/screens/score.py solfege/ui/screens/passage.py README.md
maj: 2027-01-01 20:06
---

# 160 · Remettre le compte à rebours pour jouer un morceau entier

**Fait** · évolution · mis à jour le 2027-01-01 20:06

## Description

« Commencer » relance 3, 2, 1, Go ! avant que la barre parte, comme pour un passage. Revient sur le ticket 123.

- **Jouer** : compte à rebours, un morceau entier comme un passage
- **Écouter** : toujours sans compte à rebours
- **Origine** : discussion 24 de l'appli

## Journal

### 2027-01-01 20:06 · Fait

« Commencer » relance 3, 2, 1, Go ! avant la barre, pour un morceau entier comme pour un passage.

- **Fait** : le compte part aussi quand on commence au milieu du morceau ; la barre attend à sa place
- **Inchangé** : « Écouter » démarre sans compte à rebours
- **Tests** : 1117 réussis, 6 ignorés ; jouer, écouter et arrêter pendant le compte essayés sur ordinateur, sans micro
- **Reste** : essayer sur un téléphone

### 2027-01-01 20:05 · Pris (session c27ad38b)
