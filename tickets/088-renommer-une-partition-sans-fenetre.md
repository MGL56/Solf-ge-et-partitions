---
titre: Renommer une partition sans fenêtre
type: evolution
statut: fait
session: 3bd38809-fd68-5d40-ad97-31c88cfdd009
fichiers: solfege/ui/widgets.py solfege/ui/screens/library.py solfege/ui/screens/score.py
maj: 2026-12-29 15:30
---

# 088 · Renommer une partition sans fenêtre

**Fait** · évolution · mis à jour le 2026-12-29 15:30

## Description

Le nom devient modifiable sur place, au lieu d'ouvrir une fenêtre.

- **Liste « Morceaux »** : le crayon ouvre la saisie dans la carte
- **Partition ouverte** : toucher le titre ouvre la saisie dans la barre du haut
- Suite du ticket 037

## Journal

### 2026-12-29 15:30 · Note

Numéro changé de 085 à 088 : le 085 est déjà pris dans les pull requests 54, 56 et 58.

### 2026-12-29 15:30 · Fait

Le nom d'une partition se change sur place, sans fenêtre.

- **Fait** : saisie dans la carte (crayon) et dans la barre du haut (titre ou menu « Renommer »)
- **Fait** : Entrée ou un toucher ailleurs enregistre, retour annule, un nom vide garde l'ancien
- **Fait** : une carte en bas de liste remonte pour ne pas être cachée par le clavier
- **Tests** : 428 tests passent, 2 ignorés ; gestes simulés sur ordinateur
- **Reste** : vérifier sur le téléphone, avec le vrai clavier

### 2026-12-29 15:29 · Pris (session 3bd38809)
