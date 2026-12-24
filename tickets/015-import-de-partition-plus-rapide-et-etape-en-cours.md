---
titre: Import de partition plus rapide et étape en cours affichée
type: evolution
statut: fait
session: 0b5eeb92-a8cd-47b6-ad5c-faad71f56e88
fichiers: omr_server/app.py omr_server/photo.py omr_server/requirements.txt omr_server/README.md omr_server/tests/test_app.py solfege/core/library.py tests/test_scores.py
maj: 2026-12-22 15:10
---

# 015 · Import de partition plus rapide et étape en cours affichée

**Fait** · évolution · mis à jour le 2026-12-22 15:10

## Description

- Interroger le serveur OMR plus souvent (4 s -> 1 s).
- Afficher l'étape en cours : préparation, reconnaissance, audio.
- Ramener les PDF à 20 px d'interligne comme les photos (vitesse et qualité à mesurer sur de vrais PDF).

## Journal

### 2026-12-22 15:10 · Note

`omr-local` remplacé par la nouvelle version.

- Ancien conteneur gardé arrêté : `omr-local-ancien`, image `omr-server:avant-ticket15`.
- **Reste** : APK.

### 2026-12-22 15:06 · Fait

Import plus rapide, avec l'étape affichée.

- Interrogation chaque seconde.
- Étape et page en cours renvoyées par le serveur et affichées.
- PDF réduits à 20 px d'interligne au-delà de 22 px (repli sur l'original en cas d'erreur).
- **Mesuré**, de 26 à 20 px : 55 -> 34 s et 80 -> 36 s.
- **Tests** : 161 appli, 18 serveur, essai de bout en bout PDF + photo.
- **Reste** à déployer : serveur `omr-local` à reconstruire, APK à publier.

### 2026-12-22 15:06 · Note

`solfege/ui/screens/library.py` est aussi modifié (texte de l'étape en cours).

### 2026-12-22 14:59 · Pris (session 0b5eeb92)
