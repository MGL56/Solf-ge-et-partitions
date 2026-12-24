---
titre: Compiler l'APK avec un bouton sur GitHub
type: technique
statut: fait
session: 5a046e73-b74d-5bb0-b8a7-8f38b4ab0723
fichiers: .github/workflows/apk.yml .github/android/Dockerfile .github/android/compile.sh .dockerignore README.md
maj: 2026-12-24 13:00
---

# 031 · Compiler l'APK avec un bouton sur GitHub

**Fait** · technique · mis à jour le 2026-12-24 13:00

## Description

Compiler l'APK sans PC, en quelques minutes, depuis la page Actions de GitHub.

- **Image** : outils Android, Python et Kivy compilés une seule fois, gardés sur ghcr.io
- **Bouton** : lancement manuel ; l'APK se télécharge depuis la page de la compilation
- **Signature** : clé du PC dans un secret GitHub, pour installer par-dessus l'appli existante

## Journal

### 2026-12-24 13:00 · Fait

L'APK se compile sur GitHub en 3 min 15, signé avec la clé du PC.

- **Fait** : image de compilation sur ghcr.io (17 min, une seule fois), refaite seulement si la recette change.
- **Fait** : bouton « Compiler l'APK » (onglet Actions), visible une fois sur main.
- **Fait** : clé lue dans un secret et vérifiée ; un message dit ce qui manque si la copie est mauvaise.
- **Tests** : compilation réussie sur GitHub avec la clé du PC (clé vérifiée, APK non inspecté).
- **Reste** : installation sur le téléphone à confirmer ; premier essai du bouton après fusion.

### 2026-12-24 12:28 · Pris (session 5a046e73)
