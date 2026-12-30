---
titre: Retirer « Aide et suggestions » des Réglages
type: evolution
statut: fait
session: 37d68dbd-9249-591e-83da-ee94cd3f06d3
fichiers: solfege/ui/screens/settings.py solfege/lang/de.json solfege/lang/en.json solfege/lang/es.json solfege/lang/it.json README.md
maj: 2026-12-29 22:57
---

# 110 · Retirer « Aide et suggestions » des Réglages

**Fait** · évolution · mis à jour le 2026-12-29 22:57

## Description

L'aide s'ouvre depuis l'accueil ; son lien dans les Réglages fait doublon.

- **À retirer** : le lien « Aide et suggestions » de l'écran Réglages
- **À garder** : la tuile « Aide » de l'accueil, et la politique de confidentialité dans Réglages > Données

## Journal

### 2026-12-29 22:57 · Fait

Le lien « Aide et suggestions » n'est plus dans les Réglages ; l'aide s'ouvre avec la tuile « Aide » de l'accueil.

- **Fait** : lien et ses traductions retirés, README corrigé
- **Vérifié** : la tuile de l'accueil ouvre l'aide, le didacticiel pointe déjà vers elle, et la politique de confidentialité reste dans Données
- **Tests** : toute la suite passe

### 2026-12-29 22:57 · Pris (session 37d68dbd)
