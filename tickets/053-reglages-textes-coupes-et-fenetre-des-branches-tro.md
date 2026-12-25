---
titre: Réglages : textes coupés et fenêtre des branches trouée
type: bug
statut: fait
session: a308a999-f81f-5a3e-8f6f-f88c7e3eb8ac
fichiers: solfege/ui/widgets.py
maj: 2026-12-24 18:24
---

# 053 · Réglages : textes coupés et fenêtre des branches trouée

**Fait** · bug · mis à jour le 2026-12-24 18:24

## Description

Dans les Réglages, des textes sont coupés ou débordent quand l'écran est étroit ou le texte agrandi, et la fenêtre « Branche à tester » a un grand vide.

- **Sous-titres** des interrupteurs coupés en fin de ligne
- **Choix** « Aucun » et « Manuel » cassés en deux (« Aucu / n »)
- **Fenêtre des branches** : vide de 100 dp sous le titre quand il n'y a pas de message

## Journal

### 2026-12-24 18:24 · Fait

Les textes des Réglages ne sont plus coupés et la fenêtre des branches n'a plus de vide.

- **Fait** : interrupteurs et boutons qui grandissent avec leur texte ; texte des choix réduit si un mot dépasse
- **Fait** : pas de ligne vide dans une fenêtre sans message
- **Portée** : composants partagés de widgets.py, donc aussi Planning, Progrès et les exercices
- **Tests** : 312 passent, 4 ignorés ; écrans contrôlés sur ordinateur, texte normal et agrandi à 130 %
- **Reste** : essai sur téléphone

### 2026-12-24 18:23 · Pris (session a308a999)
