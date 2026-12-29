---
titre: Changer de mode clair ou sombre sans redémarrer
type: evolution
statut: fait
session: f00356f0-83de-5ca3-bc5f-5e332b66a28b
fichiers: main.py solfege/ui/theme.py solfege/ui/widgets.py solfege/ui/screens/settings.py solfege/ui/screens/home.py solfege/ui/screens/pieces.py
maj: 2026-12-29 17:34
---

# 095 · Changer de mode clair ou sombre sans redémarrer

**Fait** · évolution · mis à jour le 2026-12-29 17:34

## Description

Le choix Clair ou Sombre s'applique tout de suite, en restant dans Réglages.

- Plus de fenêtre « Redémarrer »
- Tous les écrans et les icônes du système suivent, dans les deux sens

## Journal

### 2026-12-29 17:34 · Fait

Le choix Clair ou Sombre s'applique tout de suite, sans redémarrer.

- **Fait** : l'appli recrée ses écrans avec les nouvelles couleurs et reste sur Réglages, au même endroit de la page.
- **À savoir** : une couleur du thème ne se lit plus à l'import. `tests/test_theme.py` le vérifie.
- **Tests** : suite complète, bascules répétées dans les deux sens, écrans comparés à un démarrage direct.
- **Reste** : essai sur un téléphone, avec la barre d'état.

### 2026-12-29 17:30 · Pris (session f00356f0)
