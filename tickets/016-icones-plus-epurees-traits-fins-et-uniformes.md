---
titre: Icônes plus épurées (traits fins et uniformes)
type: evolution
statut: fait
session: 70556ce9-89ff-4918-a227-724df9ddab17
fichiers: solfege/ui/widgets.py
maj: 2026-12-22 15:25
---

# 016 · Icônes plus épurées (traits fins et uniformes)

**Fait** · évolution · mis à jour le 2026-12-22 15:25

## Description

Retour utilisateur sur les icônes de l'accueil et du sélecteur Lecture / Écriture : traits pas assez épurés.

- Une seule épaisseur fine.
- Moins de détails, moins d'aplats.

## Journal

### 2026-12-22 15:25 · Fait

Icônes `ModeIcon` et `TaskButton` redessinées (`widgets.py`).

- Épaisseur unique `ICON_STROKE` = 0.8 dp (demi-épaisseur Kivy, donc 1,6 dp visibles).
- Moins de détails et d'aplats.
- **Tests** : 163 OK, rendu vérifié par capture (densité 3 et accueil).
- **Non fait** : essai sur téléphone, captures de `docs/presentation` à refaire.

### 2026-12-22 15:25 · Pris (session 70556ce9)
