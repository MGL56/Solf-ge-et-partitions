---
titre: Un seul lecteur pour un passage et pour tout le morceau
type: evolution
statut: fait
session: c81e358c-6ccc-56b1-b157-5af846a28745
fichiers: solfege/ui/screens/passage.py solfege/ui/screens/score.py solfege/ui/screens/pieces.py solfege/ui/play_along.py solfege/ui/practice.py solfege/core/pieces.py main.py tests/test_practice.py tools/demo_data.py README.md
maj: 2027-01-01 15:02
---

# 137 · Un seul lecteur pour un passage et pour tout le morceau

**Fait** · évolution · mis à jour le 2027-01-01 15:02

## Description

Remarque de Maxime, envoyée depuis l'appli : l'affichage change selon qu'on joue quelques mesures ou toute la partition.

- **Attendu** : le lecteur de la partition entière sert aussi aux passages
- **Tempo** : visible aussi quand la barre est repliée ; Maxime ne l'a pas trouvé

## Journal

### 2027-01-01 15:02 · Fait

Un passage s'ouvre dans le même lecteur que la partition entière.

- **Commun** : barre à déplacer, temps, tempo, pédale, mesures par ligne, plein écran, « Écouter » et « Commencer »
- **Propre au passage** : compte à rebours, tempo visé, durée de la séance, « J'ai terminé », icône pour tourner l'écran
- **Tempo** : affiché aussi quand la barre est repliée ; le toucher la déplie
- **Son** : « Écouter » suit maintenant le tempo choisi ; il est toujours fabriqué sur le téléphone, même avec un serveur
- **Code** : PassageScreen (screens/passage.py) hérite de ScoreScreen
- **Tests** : suite complète réussie, parcours simulé sur ordinateur, sans micro
- **Reste** : essayer au micro sur le téléphone

### 2027-01-01 15:02 · Pris (session c81e358c)

### 2027-01-01 15:01 · Pris (session c81e358c)
