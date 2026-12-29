---
titre: Choisir la langue de l'appli (5 langues)
type: evolution
statut: fait
session: 98d31754-c2af-5865-bb96-5e66152886a9
fichiers: main.py solfege tests README.md tools/screenshots.py
maj: 2026-12-29 22:16
---

# 104 · Choisir la langue de l'appli (5 langues)

**Fait** · évolution · mis à jour le 2026-12-29 22:16

## Description

Choisir sa langue au premier lancement, puis dans Réglages ; tous les textes suivent.

- **Langues** : français, anglais, allemand, italien, espagnol
- **Premier lancement** : écran de choix, avant la visite guidée
- **Réglages** : changement immédiat, sans redémarrer

## Journal

### 2026-12-29 22:16 · Fait

On choisit sa langue au premier lancement et dans Réglages, et tous les textes suivent.

- **Fait** : français, anglais, allemand, italien et espagnol ; noms des notes adaptés à la langue (C D … H en allemand), dates et titres du catalogue compris
- **À savoir** : tout nouveau texte s'écrit tr("...") puis se traduit dans solfege/lang/ ; tools/translations.py liste ce qui manque, tests/test_i18n.py le vérifie
- **Tests** : 673 passés, tous les écrans ouverts dans les 5 langues sur écran normal et étroit
- **Reste** : le nom du canal de notifications Android et les rapports de plantage sont en français ; traductions à faire relire

### 2026-12-29 21:44 · Pris (session 98d31754)

### 2026-12-29 21:41 · Note

Langues demandées par l'utilisateur : français, anglais, allemand, italien, espagnol.
