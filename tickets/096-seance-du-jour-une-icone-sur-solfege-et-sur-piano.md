---
titre: Séance du jour : une icône sur Solfège et sur Piano
type: evolution
statut: fait
session: 8139feb7-a23b-5652-9d00-7018f04c0707
fichiers: solfege/ui/widgets.py solfege/ui/screens/home.py solfege/ui/screens/stats.py solfege/ui/screens/plan.py solfege/ui/screens/journey.py
maj: 2026-12-29 17:37
---

# 096 · Séance du jour : une icône sur Solfège et sur Piano

**Fait** · évolution · mis à jour le 2026-12-29 17:37

## Description

Une icône accompagne le texte des boutons « Solfège » et « Piano » de l'accueil.

- **Icônes** : celles des rubriques, croches pour le solfège et touches pour le piano
- **Ailleurs** : mêmes icônes sur les onglets Solfège / Piano ou Morceaux (Mon parcours, Progrès, Planning)

## Journal

### 2026-12-29 17:37 · Fait

Une icône accompagne « Solfège », « Piano » et « Morceaux » sur les boutons et les onglets.

- **Fait** : accueil, Mon parcours, Progrès, Planning ; mêmes icônes que les rubriques
- **Tests** : 472 passed, 2 skipped ; écrans vérifiés sur ordinateur, clair et sombre
- **Reste** : essayer sur le téléphone

### 2026-12-29 17:32 · Note

Icônes prêtes, en attente d'accord avant commit.

- **Fait** : croches sur « Solfège », touches sur « Piano » et « Morceaux » ; accueil, Mon parcours, Progrès, Planning
- **À savoir** : `CheckButton` devient `IconButton` (icône et coche) ; `SUBJECT_ICONS` dans widgets.py
- **Tests** : 472 passed, 2 skipped ; écrans vérifiés sur ordinateur, clair et sombre

### 2026-12-29 17:31 · Pris (session 8139feb7)
