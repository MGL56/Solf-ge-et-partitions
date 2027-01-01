---
titre: Déplacer la barre sur la partition
type: evolution
statut: fait
session: 77dd94e0-bcd0-5743-a9a6-fbc2e3e76416
fichiers: solfege/ui/score_view.py solfege/ui/screens/score.py solfege/ui/play_along.py solfege/ui/player.py solfege/core/playback.py solfege/core/listening.py solfege/core/tour.py solfege/lang/en.json solfege/lang/de.json solfege/lang/it.json solfege/lang/es.json README.md
maj: 2027-01-01 14:43
---

# 132 · Déplacer la barre sur la partition

**Fait** · évolution · mis à jour le 2027-01-01 14:43

## Description

Demande de Maxime : pouvoir déplacer la barre comme on veut sur la partition.

- **Glisser** la barre avec le doigt, d'une ligne à l'autre, à l'arrêt comme pendant la lecture
- **Jouer et Écouter** partent de l'endroit où est la barre

## Journal

### 2027-01-01 14:43 · Fait

La barre se déplace avec le doigt sur toute la partition, et « Écouter » comme « Commencer » partent de là.

- **Fait** : poignée sur la barre, glissée d'une ligne à l'autre ; la page défile près du haut et du bas
- **Au lâcher** : la barre se pose sur la note la plus proche ; dans une reprise, le tour en cours est gardé
- **Pendant le jeu** : la barre attend tant que le doigt la tient, puis l'écoute du piano repart de là
- **Après un arrêt** : la barre revient à l'endroit d'où elle était partie
- **Tests** : suite complète réussie, gestes simulés sur ordinateur
- **Reste** : essayer sur le téléphone

### 2027-01-01 14:39 · Pris (session 77dd94e0)
