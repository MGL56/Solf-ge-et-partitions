---
titre: Version Play Store (AAB) avec le bouton de compilation
type: evolution
statut: en-cours
session: a42e87ab-086c-554b-b44d-ac7978900882
fichiers: .github/workflows/apk.yml .github/android/Dockerfile .github/android/compile.sh .github/android/play-key.sh build_apk.sh buildozer.spec p4a_hook.py main.py solfege/ui/screens/settings.py tools/check_play.py tests/test_play.py README.md
maj: 2026-12-29 22:31
---

# 108 · Version Play Store (AAB) avec le bouton de compilation

**En cours** · évolution · mis à jour le 2026-12-29 22:31

## Description

Le bouton « Compiler l'APK » peut aussi produire le fichier signé pour Google Play.

- **Android 16** : l'appli vise l'API 36, exigée par Google (APK et Play Store)
- **Sans mode test** : Google interdit le téléchargement de code ; il reste dans l'APK
- **Appli à part** : identifiant org.solfege.pianauta, pour garder les deux sur le téléphone
- **Vérifié à la compilation** : pages mémoire de 16 Ko, absence du mode test

## Journal

### 2026-12-29 22:31 · Note

Codé, reste à compiler sur GitHub.

- **Clé d'envoi** : même clé que l'APK, avec un certificat au nom de Pianauta (play-key.sh)
- **Fichiers en commun** avec le ticket 33 : apk.yml, README.md, main.py, settings.py

### 2026-12-29 22:30 · Pris (session a42e87ab)
