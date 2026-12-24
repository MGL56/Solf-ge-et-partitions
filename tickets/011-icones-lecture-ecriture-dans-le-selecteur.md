---
titre: Icônes Lecture / Écriture dans le sélecteur
type: evolution
statut: fait
session: 0dc49fc6-b1f8-4ce1-bf29-9c2ede1c79fa
fichiers: solfege/ui/widgets.py
maj: 2026-12-22 14:39
---

# 011 · Icônes Lecture / Écriture dans le sélecteur

**Fait** · évolution · mis à jour le 2026-12-22 14:39

## Description

Icônes à gauche du texte, à l'accueil et dans Statistiques :

- Lecture : touches de piano ;
- Écriture : crayon sur une ligne de portée.

## Journal

### 2026-12-22 14:39 · Fait

`TaskButton` dans `widgets.py`.

- `Segmented` l'utilise pour les valeurs read/write : `home.py` et `stats.py` (réservés par le ticket 7) n'ont donc pas été modifiés.
- **Tests** : 153 OK, rendu vérifié par capture.
- **Non testé** : appui.

### 2026-12-22 14:39 · Pris (session 0dc49fc6)
