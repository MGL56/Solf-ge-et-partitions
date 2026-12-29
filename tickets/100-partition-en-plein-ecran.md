---
titre: Partition en plein écran
type: evolution
statut: fait
session: 2897a4d0-8295-51be-8d93-fd790152fc10
fichiers: solfege/ui/screens/score.py solfege/ui/widgets.py solfege/platform/display.py main.py solfege/core/tour.py README.md
maj: 2026-12-29 21:42
---

# 100 · Partition en plein écran

**Fait** · évolution · mis à jour le 2026-12-29 21:42

## Description

Pouvoir masquer le bandeau du haut d'une partition, même sans la jouer.

- **Bouton plein écran** : dans la barre de lecture, au même endroit pour revenir
- **Masqué** : bandeau, barres d'Android, commandes réduites à une ligne
- **Suite du ticket 024** : le bandeau ne s'effaçait que pendant la lecture

## Journal

### 2026-12-29 21:42 · Fait

Un bouton plein écran masque le bandeau d'une partition, à l'arrêt comme pendant la lecture.

- **Fait** : bouton dans la barre de lecture (le même pour revenir), retour du téléphone, barres d'Android masquées (Android 11 et plus), commandes réduites à une ligne
- **Quitté tout seul** : autre partition, correction, son indisponible
- **Visite guidée** : étape « Écouter » mise à jour (version 4)
- **Tests** : 535 tests OK, 5 ignorés ; parcours joué en portrait et en paysage sur ordinateur
- **Reste** : vérifier sur le téléphone que les barres d'Android s'effacent

### 2026-12-29 21:40 · Pris (session 2897a4d0)
