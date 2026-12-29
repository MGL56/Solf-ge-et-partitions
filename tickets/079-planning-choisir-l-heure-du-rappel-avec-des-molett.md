---
titre: Planning : choisir l'heure du rappel avec des molettes
type: evolution
statut: fait
session: faa82c0a-662f-5e0a-bbba-4774e8cdc8f7
fichiers: solfege/ui/widgets.py solfege/ui/screens/plan.py solfege/core/planning.py tests/test_planning.py
maj: 2026-12-29 12:25
---

# 079 · Planning : choisir l'heure du rappel avec des molettes

**Fait** · évolution · mis à jour le 2026-12-29 12:25

## Description

Régler l'heure du rappel au « − / + », cran par cran, est pénible.

- L'heure s'affiche en un seul champ (18:30)
- On la touche : une fenêtre avec deux molettes à faire défiler, heures et minutes
- Même réglage pour le solfège et les morceaux

## Journal

### 2026-12-29 12:25 · Fait

L'heure du rappel se choisit avec deux molettes, heures et minutes.

**Fait**
- Planning : un champ « 18:30 » à toucher, à la place des quatre boutons − / +
- Fenêtre avec deux molettes sans fin (minutes de 5 en 5), Annuler / Valider
- Trois valeurs visibles au lieu de cinq quand le téléphone est couché
- Composants réutilisables : `TimeField` et `WheelPicker` dans `widgets.py`

**Tests**
- Suite complète : 379 réussis, 2 ignorés
- Essai dans l'appli sur ordinateur, debout et couché : glisser, élan, appui, valider, retour

**Reste**
- Essayer le geste sur un vrai téléphone

### 2026-12-29 12:24 · Pris (session faa82c0a)
