---
titre: Extension VS Code pour parcourir les tickets
type: technique
statut: fait
session: 1e9a3108-4fbb-4163-8ec0-79b7891e64d3
fichiers: tools/vscode-tickets Taskfile.yml .gitignore
maj: 2026-12-22 14:52
---

# 013 · Extension VS Code pour parcourir les tickets

**Fait** · technique · mis à jour le 2026-12-22 14:52

## Description

Petite extension VS Code, en lecture seule :

- panneau latéral listant les tickets par statut (en cours, à faire, faits, abandonnés) et les idées ;
- mise à jour automatique, recherche, ouverture d'un clic.

## Journal

### 2026-12-22 14:52 · Fait

Extension dans `tools/vscode-tickets` (JS sans dépendance, lecture seule).

- Tâche `tickets:vscode` pour construire et installer ; `*.vsix` ignoré par git.
- **Tests** : 4 tests node OK, essai dans un VS Code isolé sous Xvfb (groupes, pastille, mise à jour auto, aperçu, recherche).
- **Non fait** : installation dans le VS Code de l'utilisateur, commit.

### 2026-12-22 14:49 · Pris (session 1e9a3108)
