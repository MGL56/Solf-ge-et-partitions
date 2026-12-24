---
titre: Tickets Markdown plus digestes à lire
type: technique
statut: fait
session: 6386fcac-658c-41c7-a3b4-7a290f926f4f
fichiers: tools/ticket.py tools/vscode-tickets/model.js tools/vscode-tickets/extension.js tools/vscode-tickets/test/model.test.js CLAUDE.md
maj: 2026-12-22 15:27
---

# 017 · Tickets Markdown plus digestes à lire

**Fait** · technique · mis à jour le 2026-12-22 15:27

## Description

Retravailler la mise en forme des tickets (existants et générés par tools/ticket.py) pour qu'ils se lisent facilement.

## Journal

### 2026-12-22 15:27 · Fait

Tickets reformatés, et `tools/ticket.py` produit désormais cette mise en forme.

- **Format** : titre et statut en haut, journal du plus récent au plus ancien, un titre par entrée.
- **Textes multilignes** conservés par `-d`, `note`, `done`, `release`, `drop` ; consigne de rédaction dans `CLAUDE.md`.
- **Tickets 001 à 016** : paragraphes découpés en puces, sans perte de contenu.
- **Extension VS Code** adaptée au nouveau journal.
- **Tests** : 4 tests node OK, commandes de l'outil essayées dans un dossier temporaire.
- **Reste** : réinstaller l'extension (`task tickets:vscode`). Non committé.

### 2026-12-22 15:26 · Pris (session 6386fcac)
