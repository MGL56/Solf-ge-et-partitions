---
titre: Compiler l'APK avec un bouton sur GitHub
type: technique
statut: en-cours
session: 5a046e73-b74d-5bb0-b8a7-8f38b4ab0723
fichiers: .github/workflows/apk.yml .github/android/Dockerfile .github/android/compile.sh .dockerignore README.md
maj: 2026-12-24 12:28
---

# 031 · Compiler l'APK avec un bouton sur GitHub

**En cours** · technique · mis à jour le 2026-12-24 12:28

## Description

Compiler l'APK sans PC, en quelques minutes, depuis la page Actions de GitHub.

- **Image** : outils Android, Python et Kivy compilés une seule fois, gardés sur ghcr.io
- **Bouton** : lancement manuel ; l'APK se télécharge depuis la page de la compilation
- **Signature** : clé du PC dans un secret GitHub, pour installer par-dessus l'appli existante

## Journal

### 2026-12-24 12:28 · Pris (session 5a046e73)
