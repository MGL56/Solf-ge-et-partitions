---
titre: Mode sombre dans Réglages
type: evolution
statut: fait
session: f00356f0-83de-5ca3-bc5f-5e332b66a28b
fichiers: main.py solfege/ui/theme.py solfege/ui/widgets.py solfege/ui/screens/settings.py solfege/platform/display.py tools/screenshots.py
maj: 2026-12-29 12:34
---

# 080 · Mode sombre dans Réglages

**Fait** · évolution · mis à jour le 2026-12-29 12:34

# 80 · Mode sombre dans Réglages

**À faire** · évolution · mis à jour le 2026-12-29 12:30

## Description

Un mode sombre au choix dans Réglages ; les couleurs actuelles restent celles par défaut.

- Couleurs : maquette « Nocturne » (fond presque noir, cartes bleu nuit, boutons ambre)
- Partitions, portées et graphiques suivent aussi le mode
- Les couleurs des mains, du juste et de l'erreur restent faciles à distinguer

## Journal

### 2026-12-29 12:34 · Fait

Mode sombre dans Réglages > Apparence ; le mode clair ne change pas.

- **Fait** : couleurs sombres dans theme.py, choix Clair ou Sombre, redémarrage proposé, icônes système assorties
- **Fait** : option --dark de tools/screenshots.py
- **Tests** : 380 réussis, une vingtaine d'écrans relus en sombre, mode clair comparé à l'ancien
- **Reste** : vérifier le redémarrage et les barres système sur le téléphone ; l'image de lancement reste claire

### 2026-12-29 12:34 · Note

Couleurs lues au démarrage : changer de mode redémarre l'appli. Pour un nouvel écran, passer par theme.* (ON_ACCENT pour le texte sur un bouton, BLUE quand le sens est « bleu »), jamais de couleur en dur.

### 2026-12-29 12:31 · Pris (session f00356f0)
